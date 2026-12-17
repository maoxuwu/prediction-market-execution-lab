"""Build the two offer tables from local archive files. Optional, needs DuckDB 1.4.4."""

import argparse
import csv
import json
from bisect import bisect_left
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path

from .offers import DATA, PENNY, SPAN, Bid, Quote, Window, check, read_csv
from .rebuild_cent_bids import verify
from .rebuild_withdrawals import catalog

MANIFEST = json.loads((DATA / "offer_sources.json").read_text())


def states(events, yes):
    """Join complementary displays, without sorting events within a millisecond."""
    previous = None
    for ms, rows in groupby(events, key=lambda r: r[0]):
        heads = {0: set(), 1: set()}
        sizes = {0: set(), 1: set()}
        for _, token, kind, side, price, size, bid, ask in rows:
            if kind == "book":
                previous = None
                continue
            if token != yes:
                bid, ask = 1000 - ask, 1000 - bid
                price = 1000 - price
                side = "SELL" if side == "BUY" else "BUY"
            heads[token].add((bid, ask))
            if side == "SELL" and price == ask:
                sizes[token].add(size)

        # An unmatched, crossed or conflicting top invalidates the carried state.
        if len(heads[0]) != 1 or heads[0] != heads[1]:
            previous = None
            yield Quote(ms, -1, -1, -1, 0)
            continue
        bid, ask = next(iter(heads[0]))
        if not 0 <= bid < ask <= 1000:
            previous = None
            yield Quote(ms, -1, -1, -1, 0)
            continue
        stamp, size = -1, 0
        if sizes[0] or sizes[1]:
            if sizes[0] == sizes[1] and min(sizes[0]) > 0:
                stamp, size = ms, min(sizes[0])
        elif previous and previous.ask == ask:
            stamp, size = previous.size_ms, previous.size
        previous = Quote(ms, bid, ask, stamp, size)
        yield previous


def ticks(db, k, stop):
    return db.execute(
        """select ms,yn,kind,side,p,sz,b,a from tape
          where k=? and ms<? and kind in ('price_change','book') order by ms""",
        [k, stop],
    ).fetchall()


def extract(db, key, yes, stop):
    values = [key, yes, stop]
    n, low = db.execute(
        """select count(*),min(a) from tape where k=? and yn=? and ms<? and kind='price_change'""",
        values,
    ).fetchone()
    check(n and low is not None, "No coverage")
    sale, tick = db.execute(
        """select ms, p from tape where k=? and yn=? and ms<?
           and kind='last_trade_price' and side='SELL' and p between 1 and 10
           order by ms,p limit 1""",
        values,
    ).fetchone() or (-1, -1)
    samples = []
    offer = -1
    if sale >= 0 or low <= PENNY:
        rows = list(states(ticks(db, key, stop), yes))
        offer = next((r.ms for r in rows if 0 < r.ask <= PENNY), -1)
        selected = set()
        for start in (offer, sale):
            if start >= 0:
                i = bisect_left(rows, start, key=lambda r: r.ms)
                j = bisect_left(rows, start + SPAN + 1, key=lambda r: r.ms)
                selected.update(range(max(0, i - 1), j))
        samples = [rows[i] for i in sorted(selected)]
    return Window(stop, n, low, sale, tick, offer), samples


def prepare(db, markets):
    catalog(db, markets)
    bids = dict(read_csv(DATA / "bids.csv", Bid))
    db.execute(
        "create table roster(id int, k int, yn int, stop int, race varchar, d date)"
    )
    db.executemany(
        "insert into roster values (?,?,?,?,?,?)",
        [
            (i, k, bids[i].yes, end, bids[i].event, bids[i].day)
            for i, k, end in MANIFEST["roster"]
        ],
    )
    n, unique = db.sql("""select count(*),count(distinct id) from roster
        join markets using(k,d,race)""").fetchone()
    check(n == unique == len(MANIFEST["roster"]), "Universe mismatch")


def create_tape(db, path, day):
    db.execute(
        """create or replace temp table tape as
           select k,yn,(event_ts_ms::bigint-(anchor+86400)*1000)::int ms,
             event_type as kind,side,round(price*1000)::int p,round(size*100)::bigint sz,
             round(best_bid*1000)::int b,round(best_ask*1000)::int a,
             greatest(abs(price*1000-round(price*1000)),abs(best_bid*1000-round(best_bid*1000)),
                 abs(best_ask*1000-round(best_ask*1000)),
                 if(event_type='price_change',abs(size*100-round(size*100)),0)) as grid_error
           from read_parquet(?, hive_partitioning=false)
           join tokens using(asset_id) where d=?
           and k in (select k from roster)
           and event_ts_ms >= (anchor+86400)*1000 and event_ts_ms < (anchor+104400)*1000
           and event_type in ('price_change','book','last_trade_price')""",
        [str(path), day],
    )
    bad = db.sql("""select count(*) from tape where grid_error>1e-5 or kind='price_change' and
        (p is null or sz is null or b is null or a is null or sz<0 or p<=0 or p>=1000
         or side is null or side not in ('BUY','SELL'))""").fetchone()[0]
    check(not bad, "Unexpected price update")


def partition(db, path, day):
    create_tape(db, path, day)
    items = db.execute(
        "select id,k,yn,stop from roster where d=? order by id", [day]
    ).fetchall()
    for i, k, yes, stop in items:
        yield i, *extract(db, k, yes, stop)


def write(rows, output):
    check(
        len(rows) == len({i for i, _, _ in rows}) == len(MANIFEST["roster"]),
        "Missing window",
    )
    output.mkdir()
    for name, schema in [("windows", Window), ("paths", Quote)]:
        with (output / f"offer_{name}.csv").open("x", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["id", *schema._fields])
            for i, w, path in sorted(rows):
                for r in [w] if schema is Window else path:
                    writer.writerow((i, *r))


def main():
    import duckdb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markets", type=Path)
    parser.add_argument("orderbook_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    verify(args.markets, "markets_full.parquet")
    with duckdb.connect() as db:
        db.execute("set timezone='UTC'; set threads=2")
        prepare(db, args.markets)
        rows = []
        for name in MANIFEST["files"]:
            path = args.orderbook_root / name
            verify(path, name, MANIFEST)
            day = date.fromisoformat(name.split("=")[1].split("/")[0]) - timedelta(
                days=1
            )
            rows.extend(partition(db, path, day))
        write(rows, args.output)


if __name__ == "__main__":
    main()
