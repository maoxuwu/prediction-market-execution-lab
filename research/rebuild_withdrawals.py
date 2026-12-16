"""Rebuild the withdrawal study from pinned, local CC BY archives using DuckDB 1.4.4."""

import argparse
import csv
import json
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import rebuild_cent_bids as cent
from .rebuild_cent_bids import allocate, require
from .withdrawals import DATA, VALIDATION, Bid, Step

EXTRA = json.loads((DATA / "withdrawal_sources.json").read_text())
PRIMARY = EXTRA["development"] + VALIDATION
EXCHANGES = [
    "0xe111180000d2663c0091e4f400237545b87b996b",
    "0xe2222d279d744050d28e00520010520000310f59",
]


def catalog(db, path):
    cent.catalog(db, path)
    db.execute(
        """
        insert into markets
        select 1061 + row_number() over(order by end_date::date, event_slug, clob_token_ids[1]),
            end_date::date, event_slug, clob_token_ids, epoch(end_date::date)::bigint
        from read_parquet(?)
        where end_date::date in (select unnest(?::date[])) and start_date < end_date::date::varchar
          and outcomes=['Yes','No'] and len(clob_token_ids)=2
          and regexp_matches(event_slug,'-primary-winner(-[0-9]+)?$')
    """,
        [str(path), PRIMARY],
    )
    db.execute("""insert into tokens
        select k,d,1,tokens[1],anchor from markets where k>1061 union all
        select k,d,0,tokens[2],anchor from markets where k>1061""")
    counts = db.sql("select count(*),count(distinct asset_id) from tokens").fetchone()
    require(counts == (6716, 6716), "Unexpected or overlapping catalogues")


def restore(db, get_file):
    """Polyflux omitted incoming summaries from June 25. Recover only the final window."""
    db.execute("""create table auxiliary(
        k bigint, yn int, sec bigint, b bigint, i int, summary boolean, buy boolean,
        q bigint, u bigint, ok boolean)""")
    for name in sorted(n for n in EXTRA["files"] if n.startswith("OrderFilled/")):
        db.execute(
            """
            insert into auxiliary
            select k,yn,timestamp-anchor,split_part(x.id,'_',2)::bigint,split_part(x.id,'_',3)::int,
                lower(taker) in (select unnest(?)),maker_direction='BUY',
                round(token_amount*1e6)::bigint,round(usdc_amount*1e6)::bigint,
                (regexp_full_match(x.id,'137_[0-9]+_[0-9]+') and taker is not null
                 and maker_direction in ('BUY','SELL') and token_amount>0
                 and usdc_amount between 0 and token_amount and fee_usdc>=0
                 and abs(token_amount*1e6-round(token_amount*1e6))<0.01
                 and abs(usdc_amount*1e6-round(usdc_amount*1e6))<0.01)
            from read_parquet(?) x join tokens on token_asset_id=asset_id where d=?
        """,
            [EXCHANGES, str(get_file(name)), VALIDATION[-1]],
        )
    # Match legs by block and log index before attaching any incoming order.
    db.execute("""
        create table last_day as select a.* from admitted a join markets using(k)
            where d='2026-06-30' and sec>=0;
        create table logs as
            select a.*, min(i) filter(summary) over(partition by k,b order by i
                rows between current row and unbounded following) j
            from auxiliary a where not exists (
                select 1 from tape t where t.resolved and t.k=a.k and t.b<=a.b)""")
    n, unique, bad = db.sql("""select count(*), count(distinct (b,i)),
        countif(ok is not true or sec<0 or sec>=172800 or j is null) from logs""").fetchone()
    require(n == unique and not bad and n > 0, "Invalid auxiliary logs")
    different = db.sql("""
        select count(*) from (select * from logs where not summary) a
        full join last_day p using(b,i)
        where (a.k,a.yn,a.sec,a.buy,a.q,a.u,false)
          is distinct from (p.k,p.yn,p.sec,p.buy,p.q,p.u,p.summary)""").fetchone()[0]
    require(not different, "The archives disagree on passive matches")
    db.execute("""create table incoming as
        select p.k,p.b,a.j,min(p.tx) tx,count(distinct p.tx) txs
        from logs a join last_day p using(b,i) where not a.summary group by 1,2,3""")
    missing = db.sql("""select count(*) from logs a left join incoming g using(k,b,j)
        where a.summary and g.txs is distinct from 1""").fetchone()[0]
    require(not missing, "Ambiguous summary")
    db.execute("""insert into admitted
        select a.k,yn,sec,a.b,tx,i,false,true,buy,q,u,true
        from logs a join incoming using(k,b,j) where a.summary""")


def reviews(tape, stop, yes):
    """First time each new whole-cent low became actionable, on the fixed grid."""
    times = [s for s, _, _ in tape]
    low = 100
    for t in range(0, stop, 300):
        i = bisect_left(times, t - 30) - 1
        if i < 0 or times[i] < t - 930:
            continue
        _, qty, cash = tape[i]
        cents = 100 * (cash if yes else qty - cash) // qty
        if cents < low:
            yield t + 5, cents
            low = cents


def flows(matches):
    steps = defaultdict(lambda: defaultdict(lambda: [0] * 5))
    for k, side, sec, buy, legs in cent.orders(matches):
        parts = [(q, u) for q, u, _ in legs]
        front = allocate(parts, buy, 2, True)
        if not front:
            continue
        # A print at second 5 survives a withdrawal at 305, but not one at 5.
        end = 5 + 300 * ((sec - 5) // 300 + 1)
        row = steps[k, side][end]
        row[0] += allocate(parts, buy, 2, False)
        row[1] += front
        bids = [(q, u) for q, u, bid in legs if bid]
        if not buy:
            row[2] += allocate(bids, False, 2, False)
        for q, u in bids:
            if q == 50 * u:
                row[3] += 1
                row[4] += q
    return steps


def compress(db, selected):
    pressure = flows(cent.read_matches(db, selected))
    ticks = defaultdict(list)
    prior = defaultdict(lambda: [0, 0])
    for k, sec, qty, cash in db.sql("""
        select k,sec,sum(q),sum(if(yn=1,u,q-u))
        from admitted join active using(k) where not summary group by 1,2 order by 1,2""").fetchall():
        ticks[k].append((sec, qty, cash))
        if sec < -30:
            prior[k][0] += qty
            prior[k][1] += cash
    stops = dict(db.sql("select k,min(sec) from tape where resolved group by 1").fetchall())
    keys = {(d, event, rank): k for (k, _), (d, event, rank, _, _) in selected.items()}
    for (k, y), (d, event, rank, _, gate) in selected.items():
        if gate != 1:
            continue
        qty, cash = prior[k]
        cents = 100 * (cash if y else qty - cash) // qty
        other = keys[d, event, 3 - rank]
        paired = selected[other, 1 - y][-1] != -1
        stop = stops.get(k, 172800)
        local = dict(reviews(ticks[k], stop, y))
        peer = dict(reviews(ticks[other], stop, 1 - y)) if paired else {}
        volume = pressure[k, y]
        path = [
            Step(t, local.get(t, 100), peer.get(t, 100), *volume.get(t, []))
            for t in sorted(local.keys() | peer.keys() | volume.keys())
        ]
        yield (k, y), Bid(d, event, rank, y, -1, cents, int(paired)), path


def rebuild(get_file):
    import duckdb

    with duckdb.connect(config={"threads": 1, "memory_limit": "1300MB"}) as db:
        db.execute("set timezone='UTC'")
        db.execute("set preserve_insertion_order=false")
        catalog(db, get_file("markets_full.parquet"))
        db.execute("""create table tape(k bigint,yn int,sec bigint,b bigint,tx varchar,
             i bigint,resolved boolean,summary boolean,buy boolean,q bigint,u bigint,ok boolean)""")
        for day in [cent.FIRST, *cent.MANIFEST["events"], *PRIMARY]:
            for offset in (-2, -1, 0, 1):
                part = date.fromisoformat(day) + timedelta(days=offset)
                cent.ingest(db, get_file(f"data/year={part.year}/day_{part}.parquet"), day)
        selected = cent.select_contracts(db)
        restore(db, get_file)
        paths = list(compress(db, selected))
        labels = db.execute(
            """select k,yn,resolved_payout from read_parquet(?)
            join tokens using(asset_id) join active using(k)""",
            [str(get_file("assets.parquet"))],
        ).fetchall()
    outcomes = {(k, y): v for k, y, v in labels}
    require(
        len(outcomes) == len(labels) and outcomes.keys() == selected.keys(),
        "Missing or duplicate labels",
    )
    result = []
    for key, bid, path in paths:
        pay = outcomes[key]
        result.append((bid._replace(pays=int(pay) if pay in (0, 1) else -1), path))
    return result


def write(rows, directory):
    directory.mkdir()
    with (
        (directory / "bids.csv").open("x", encoding="utf-8", newline="") as a,
        (directory / "bid_paths.csv").open("x", encoding="utf-8", newline="") as b,
    ):
        bids, paths = (csv.writer(f, lineterminator="\n") for f in (a, b))
        bids.writerow(["id", *Bid._fields])
        paths.writerow(["id", *Step._fields])
        for i, (bid, steps) in enumerate(rows, 1):
            bids.writerow((i, *bid))
            paths.writerows((i, *s) for s in steps)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("polyflux", type=Path)
    parser.add_argument("seventeen", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output directory")

    def get_file(name):
        source = args.seventeen if name.startswith("OrderFilled/") else args.polyflux
        path = source / name
        cent.verify(path, name, EXTRA if name in EXTRA["files"] else cent.MANIFEST)
        return path

    write(rebuild(get_file), args.output)


if __name__ == "__main__":
    main()
