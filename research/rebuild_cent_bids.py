"""Optional rebuild from local Polyflux partitions. See docs/cent-bids.md."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from dataclasses import astuple, fields
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from .cent_bids import FIRST, Token

MANIFEST = json.loads(Path(__file__).with_name("data").joinpath("cent_sources.json").read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(path, name, manifest=MANIFEST):
    size, expected = manifest["files"][name]
    digest = hashlib.sha256()
    require(path.stat().st_size == size, f"Unexpected size for {name}")
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    require(digest.hexdigest() == expected, f"Wrong digest for {name}")


def catalog(db, path):
    db.execute("create table followup(day0 date, event varchar)")
    db.executemany(
        "insert into followup values(?,?)",
        [(day, event) for day, races in MANIFEST["events"].items() for event in races],
    )
    db.execute(
        """
      create table markets as
      with selected as (
        select coalesce(day0, date '2024-11-05') as d, event_slug as race, clob_token_ids as tokens
        from read_parquet(?) left join followup on event_slug=event
        where outcomes=['Yes','No'] and len(clob_token_ids)=2 and (
          (day0 is not null and start_date<day0::varchar
            and end_date::date between day0-1 and day0+1)
          or (start_date >= '2023-01-01' and start_date<'2024-11-05' and (
            ((regexp_matches(event_slug,'-(us-senate|governor)-election-winner$')
                or event_slug='nebraska-senate-special-election') and group_item_title != 'Other')
            or ((regexp_matches(event_slug,'-presidential-election-winner(-2024)?$')
                or event_slug='presidential-election-winner-2024')
                and group_item_title in ('Donald Trump','Kamala Harris')))))
      )
      select row_number() over(order by d,race,tokens[1]) k,d,race,tokens,epoch(d)::bigint anchor
      from selected""",
        [str(path)],
    )
    db.execute("""create table tokens as select k,d,1 yn,tokens[1] asset_id,anchor from markets
             union all select k,d,0 yn,tokens[2] asset_id,anchor from markets""")
    n, unique = db.sql("select count(*),count(distinct asset_id) from tokens").fetchone()
    require(n == unique == 2122, "Unexpected contract universe")


def ingest(db, path, day):
    # The passive record and the incoming summary both carry maker role in this extract.
    db.execute(
        """
      insert into tape
      select k,yn,epoch(block_timestamp)::bigint-anchor,block_number,tx_hash,log_index,
        event_type='settlement',counterparty is null,operation_type='buy',
        round(size*1e6)::bigint,round(size*price*1e6)::bigint,
        (isfinite(price) and price>0 and price<1 and size>0
         and abs(size*1e6-round(size*1e6))<0.005
         and abs(size*price*1e6-round(size*price*1e6))<0.005
         and operation_type in ('buy','sell') and not intent_adjusted and coalesce(fee,0)=0)
      from read_parquet(?) join tokens using(asset_id)
      where d=? and (event_type='settlement' or (event_type='trade' and wallet_role='maker'))
        and epoch(block_timestamp)-anchor>=-86430""",
        [str(path), day],
    )


def select_contracts(db):
    """Select using prior trades. Load payout labels only after measuring flow."""
    bad = db.sql("""select count(*) from tape where not resolved and
        (ok is not true or i is null or tx is null or b is null or sec>=172800)""").fetchone()[0]
    require(not bad, "Malformed or unsupported log")
    db.execute("""create table admitted as
        select * from tape where not resolved and b<coalesce((
          select min(s.b) from tape s where s.k=tape.k and s.resolved),9223372036854775807)""")
    history = db.sql("""select k,count(distinct b),sum(q),sum(if(yn=1,u,q-u))
                 from admitted where not summary and sec<-30 group by k""").fetchall()
    prices = {
        k: (Fraction(c, q), q) for k, blocks, q, c in history if blocks >= 2 and q >= 100_000_000
    }
    groups = defaultdict(list)
    for k, d, race, asset in db.sql("select k,d,race,tokens[1] from markets order by k").fetchall():
        if str(d) == FIRST or k in prices:
            groups[str(d), race].append((k, int(asset)))
    selected = {}
    for (day, race), candidates in sorted(groups.items()):
        if day == FIRST:
            require(len(candidates) == 2, "Unexpected 2024 event")
        elif len(candidates) < 2:
            continue
        else:
            candidates.sort(key=lambda x: (-prices[x[0]][0], -prices[x[0]][1], x[1]))
        for book, (k, _) in enumerate(candidates[:2], 1):
            for y in (0, 1):
                gate = -1
                if k in prices:
                    ref = prices[k][0]
                    gate = int((ref if y else 1 - ref) >= Fraction(1, 5))
                selected[k, y] = (day, race, book, y, gate)
    return selected


def allocate(parts, paid_in_cash, price, front):
    """An incoming sale is share-limited. A complementary buy is cash-limited."""
    require(price in (1, 2), "Bid must be one or two cents")
    # Test the price band in integer microdollars without rounding a VWAP.
    threshold = price * 10_000
    residual = 0
    for shares, cash in parts:
        delta = cash * 1_000_000 - threshold * shares
        if delta < -shares or (front and delta <= shares):
            residual += shares - cash if paid_in_cash else shares
    return residual * 100 // (100 - price) if paid_in_cash else residual


def read_matches(db, selected):
    db.execute("create table active(k bigint primary key)")
    db.executemany("insert into active values(?)", [(k,) for k, y in selected if y])
    cur = db.execute("""select k,tx,b,i,yn,buy,summary,q,u,sec
            from admitted join active using(k) where sec>=0 order by k,b,tx,i""")
    while chunk := cur.fetchmany(20_000):
        yield from chunk


def orders(matches):
    """Yield one incoming order after reconciling its individual matches."""
    # A transaction can contain several orders. The summary ends one group.
    previous = None
    bundle = []
    for k, tx, b, i, y, buy, summary, q, u, sec in matches:
        if previous is not None and k == previous[0]:
            require(b >= previous[2] and sec >= previous[4], "Out-of-order block")
            if b == previous[2]:
                require(sec == previous[4], "Block timestamp changed")
        if previous is not None and (k, tx) == previous[:2]:
            require(b == previous[2] and i > previous[3], "Inconsistent or duplicate log")
        else:
            require(not bundle, "Missing incoming summary")
        previous = (k, tx, b, i, sec)
        if not summary:
            require(0 < u < q, "Bad maker amount")
            # A sale supplies equivalent demand on the other token. Keep the
            # original direction to distinguish observed buys from this conversion.
            bundle.append((y if buy else 1 - y, q, u if buy else q - u, buy))
            continue
        token = 1 - y if buy else y
        require(bundle and all(z == token for z, *_ in bundle), "Inconsistent directions")
        require(sum(x for _, x, _, _ in bundle) == q, "Summary quantity mismatch")
        cash = sum(x - a if buy else a for _, x, a, _ in bundle)
        require(abs(cash - u) <= 1, "Summary cash mismatch")
        yield k, token, sec, buy, [(x, a, bid) for _, x, a, bid in bundle]
        bundle = []
    require(not bundle, "Incomplete bundle")


def aggregate(matches, selected):
    """Count maker purchases once, then measure flow separately for each queue scenario."""
    totals = {key: [0] * 7 for key in selected}
    first_through = {}
    for k, token, sec, buy, legs in orders(matches):
        parts = [(q, u) for q, u, _ in legs]
        for q, u, bid in legs:
            if bid and abs(u * 100 - q) * 10_000 <= q:
                require(q == 100 * u, "One-cent approximation changed")
                totals[k, token][0] += 1
                totals[k, token][1] += q
        for j, (cents, front) in enumerate(((1, False), (1, True), (2, False), (2, True)), 2):
            amount = allocate(parts, buy, cents, front)
            totals[k, token][j] += amount
            if cents == 2 and not front and amount:
                start = first_through.setdefault((k, token), sec)
                if sec >= start + 30:
                    totals[k, token][6] += amount
    return totals


def rebuild(get_file):
    """Process one partition at a time. A file need only exist until the next call."""
    import duckdb

    with duckdb.connect(config={"threads": 1, "memory_limit": "1300MB"}) as db:
        db.execute("set timezone='UTC'")
        db.execute("set preserve_insertion_order=false")
        catalog(db, get_file("markets_full.parquet"))
        db.execute("""create table tape(k bigint,yn int,sec bigint,b bigint,tx varchar,
             i bigint,resolved boolean,summary boolean,buy boolean,q bigint,u bigint,ok boolean)""")
        for day in [FIRST, *MANIFEST["events"]]:
            for offset in (-2, -1, 0, 1):
                part = date.fromisoformat(day) + timedelta(days=offset)
                ingest(db, get_file(f"data/year={part.year}/day_{part}.parquet"), day)
        selected = select_contracts(db)
        totals = aggregate(read_matches(db, selected), selected)
        labels = db.execute(
            """select k,yn,resolved_payout from read_parquet(?)
            join tokens using(asset_id) join active using(k)""",
            [str(get_file("assets.parquet"))],
        ).fetchall()
    pays = {(k, y): p for k, y, p in labels}
    require(
        len(pays) == len(labels) and pays.keys() == selected.keys(), "Missing or duplicate labels"
    )
    rows = []
    for key, (day, event, book, y, gate) in selected.items():
        require(pays[key] in (0, 1), "Non-binary payout")
        rows.append(Token(day, event, book, y, int(pays[key]), gate, *totals[key]))
    return rows


def write(rows, path):
    with path.open("x", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow([field.name for field in fields(Token)])
        for t in rows:
            w.writerow(astuple(t))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()

    def local(name):
        path = a.source / name
        verify(path, name)
        return path

    write(rebuild(local), a.output)


if __name__ == "__main__":
    main()
