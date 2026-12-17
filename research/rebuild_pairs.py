"""Optional reconstruction of two-NO screens from pinned local Parquet files."""

import argparse
import csv
import json
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from heapq import merge
from itertools import chain
from pathlib import Path

from .pair_windows import AGE, CAP, DATA, LOT, Quote, Window, check
from .rebuild_cent_bids import verify
from .rebuild_offers import create_tape, states, ticks

MANIFEST = json.loads((DATA / "pair_sources.json").read_text())


def catalog(db, markets):
    db.execute(
        """create table candidates as
         select row_number() over(order by end_date::date,event_slug,clob_token_ids[1]) k,
         end_date::date d, event_slug race, clob_token_ids ids, epoch(end_date::date)::bigint anchor
         from read_parquet(?) where end_date::date in (select unnest(?::date[]))
         and start_date < end_date::date::varchar and outcomes=['Yes','No'] and len(clob_token_ids)=2
         and regexp_matches(event_slug,'-primary-winner(-[0-9]+)?$')""",
        [str(markets), list(MANIFEST["events"])],
    )
    db.execute("""create table tokens as
         select k,d,anchor,ids[1] asset_id,1 yn from candidates union all
         select k,d,anchor,ids[2],0 from candidates""")
    n, u = db.sql("select count(*),count(distinct asset_id) from tokens").fetchone()
    check(n == u and n, "Catalogue mismatch")


def collect(db, files):
    db.execute(
        """create table history as
        select k,yn,block_number::bigint b,epoch(block_timestamp)::bigint-anchor s,
               event_type='settlement' as terminal,log_index i,
               round(size*1e6)::bigint q,round(size*price*1e6)::bigint u,
               not coalesce(intent_adjusted,false) and price between 0 and 1 and size>0
               and abs(size*1e6-round(size*1e6))<0.005
               and abs(size*price*1e6-round(size*price*1e6))<0.005 as valid
        from read_parquet(?,hive_partitioning=false) join tokens using(asset_id)
        where epoch(block_timestamp)-anchor >= -86430 and epoch(block_timestamp)-anchor < 104400
        and (event_type='settlement' or (epoch(block_timestamp)-anchor < -30
            and event_type='trade' and wallet_role='maker' and counterparty is not null))""",
        [list(map(str, files))],
    )
    n, u, bad = db.sql("""select count(*),count(distinct (b,i)),
        countif(valid is not true or b is null or i is null)
        from history where not terminal""").fetchone()
    check(n == u and not bad, "Ambiguous historical match")


def select_pairs(db):
    screen = db.sql("""with stops as (select k,min(b) b0,min(s) cut from history
            where terminal group by k),
        prior as (select k,sum(q) qty,sum(if(yn=1,u,q-u)) as debit
            from history left join stops using(k)
            where not terminal and s>=-86430 and s< -30 and (b0 is null or b<b0)
            group by k having count(distinct b)>=2 and sum(q)>=100000000)
        select d,race,k,ids[1],qty,debit,coalesce(cut,104400)
        from candidates join prior using(k) left join stops using(k)""").fetchall()
    races = defaultdict(list)
    for d, r, k, token, q, c, cut in screen:
        races[d.isoformat(), r].append((-Fraction(c, q), -q, int(token), k, cut))
    pairs = []
    for (day, event), pool in sorted(races.items()):
        if len(pool) >= 2:
            a, b = sorted(pool)[:2]
            stop = max(0, min(a[4], b[4], 104400) - 86400) * 1000
            pairs.append((day, event, a[3], b[3], stop))
    check(dict(Counter(x[0] for x in pairs)) == MANIFEST["events"], "Screen mismatch")
    db.execute("create table roster(k bigint)")
    db.executemany(
        "insert into roster values (?)",
        [(k,) for _, _, a, b, _ in pairs for k in (a, b)],
    )
    return pairs


def measure(day, event, stop, a, b):
    """Split time at every update. Cap the overlap again when a price or size ages out."""
    left = right = None
    fresh = depth = sized = cheap = cheap_depth = joint = 0
    episodes = []
    updates = merge(((q.ms, 0, q) for q in a), ((q.ms, 1, q) for q in b))
    t = 0
    for now, side, q in chain(updates, [(stop, 0, None)]):
        if (
            now > t
            and left
            and right
            and 0 < left.bid < left.ask < 1000
            and 0 < right.bid < right.ask < 1000
        ):
            end = min(now, left.ms + AGE + 1, right.ms + AGE + 1)
            length = max(0, end - t)
            known = 0
            if min(left.size_ms, right.size_ms) >= 0:
                known = max(0, min(end, min(left.size_ms, right.size_ms) + AGE + 1) - t)
            large = known if min(left.size, right.size) >= LOT * 100 else 0
            fresh += length
            depth += known
            sized += large
            if left.ask + right.ask <= CAP:
                cheap += length
                cheap_depth += known
                joint += large
                if large:
                    if episodes and episodes[-1][1] == t:
                        episodes[-1][1] = t + large
                    else:
                        episodes.append([t, t + large])
        t = now
        if side == 0:
            left = q
        else:
            right = q
    start, end = episodes[0] if episodes else (-1, -1)
    w = Window(
        day,
        event,
        stop,
        fresh,
        depth,
        sized,
        cheap,
        cheap_depth,
        joint,
        len(episodes),
        start,
        end,
    )
    paths = []
    if episodes:
        for name, path in (("A", a), ("B", b)):
            i = bisect_right(path, start, key=lambda q: q.ms) - 1
            j = bisect_right(path, start + AGE, key=lambda q: q.ms)
            paths.extend((event, name, *q) for q in path[i:j])
    return w, paths


def quotes(db, k, stop):
    return list(states(ticks(db, k, stop), 0))


def partition(db, path, day, pairs):
    create_tape(db, path, day)
    for d, event, a, b, stop in pairs:
        if d == day:
            yield measure(day, event, stop, quotes(db, a, stop), quotes(db, b, stop))


def write(rows, output):
    output.mkdir()
    with (
        (output / "pair_windows.csv").open("x", newline="") as wf,
        (output / "pair_quotes.csv").open("x", newline="") as pf,
    ):
        windows = csv.writer(wf, lineterminator="\n")
        paths = csv.writer(pf, lineterminator="\n")
        windows.writerow(Window._fields)
        paths.writerow(("event", "leg", *Quote._fields))
        for w, values in sorted(rows):
            windows.writerow(w)
            paths.writerows(values)


def main():
    import duckdb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("polyflux_root", type=Path)
    parser.add_argument("orderbook_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--exits", action="store_true", help="Rebuild the held-position study"
    )
    args = parser.parse_args()
    run, save = partition, write
    if args.exits:
        from . import rebuild_exits

        run, save = rebuild_exits.partition, rebuild_exits.write
    inputs = {}
    for name in MANIFEST["files"]:
        root = (
            args.orderbook_root if name.startswith("orderbook/") else args.polyflux_root
        )
        inputs[name] = root / name
        verify(inputs[name], name, MANIFEST)
    with duckdb.connect() as db:
        db.execute("set timezone='UTC'; set threads=2")
        catalog(db, inputs["markets_full.parquet"])
        collect(db, [f for n, f in inputs.items() if n.startswith("data/")])
        pairs = select_pairs(db)
        rows = []
        for d in MANIFEST["events"]:
            day = date.fromisoformat(d) + timedelta(days=1)
            path = inputs[f"orderbook/date={day}/data_0.parquet"]
            rows.extend(run(db, path, d, pairs))
        save(rows, args.output)


if __name__ == "__main__":
    main()
