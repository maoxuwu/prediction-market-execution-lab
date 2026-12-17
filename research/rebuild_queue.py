"""Optional verification from three local Parquet archives. Never downloads data."""

import argparse
import json
from decimal import Decimal
from pathlib import Path

from . import queue_case as case
from .rebuild_repeat_fills import VENUES, check_file

START = 1780512300  # 2026-06-03 18:45:00 UTC
SLUG = "will-oh-se-hoon-win-the-2026-seoul-mayoral-election"
CATALOG = {"bytes": 525438325, "sha256": "1a5e24e40d7f710a7e4a5e31fc8f1883d0b5e6f6c7db16552929e80c9d6f4a13"}
TRADES = {"bytes": 300604060, "sha256": "b05edca6ea1d6ff1345848250c0ec3167cb3bbebe1c40c49ef77dc2a02534f45"}
BOOKS = {"bytes": 1491235992, "sha256": "669738e2d4079f0aca9abffbccf71de7127d9780a844cee589a3f09107cd6ad2"}


def market(db, path):
    rows = db.execute("""
        SELECT clob_token_ids, lower(condition_id)
        FROM read_parquet(?) WHERE slug=? AND outcomes=['Yes','No']
    """, [str(path), SLUG]).fetchall()
    if len(rows) != 1 or len(set(rows[0][0])) != 2:
        raise ValueError("Expected one binary market")
    tokens, condition = rows[0]
    return (*tokens, condition.removeprefix('0x'))


def quotes(db, path, assets):
    yes, no, condition = assets
    result = {}
    rows = db.execute("""
        SELECT asset_id, minute_ts, lower(condition_id), bids_json, asks_json
        FROM read_parquet(?) WHERE asset_id IN (?, ?) AND minute_ts BETWEEN ? AND ?
    """, [str(path), yes, no, START - 60, START + 240]).fetchall()
    for token, left, key, bids, asks in rows:
        # The archive labels the start of the activity minute.
        stamp = left + 60 - START
        if (token, stamp) in result or key.removeprefix('0x') != condition:
            raise ValueError("Repeated quote or different market")
        bid, ask = (json.loads(v, parse_float=Decimal)[0] for v in (bids, asks))
        result[token, stamp] = case.Quote(*map(Decimal, (*bid, *ask)))
    if len(result) != 12:
        raise ValueError("Expected six two-sided observations")
    out = []
    for t in range(0, 301, 60):
        a, b = result[yes, t], result[no, t]
        if b != case.Quote(1-a.ask, a.offered, 1-a.bid, a.size):
            raise ValueError("The two outcomes disagree")
        out.append(a)
    return tuple(out)


def executions(db, path, assets):
    yes, no, _ = assets
    # Work in microdollars and millionths of one share. Project away all identities after grouping.
    db.execute(f"""
        CREATE OR REPLACE TEMP TABLE tape AS
        SELECT timestamp-? AS dt, lower(order_hash) AS ord_id,
               lower(taker) IN {VENUES} AS incoming, token_asset_id=? AS is_yes,
               maker_direction='BUY' AS buy, round(token_amount*1e6)::BIGINT AS q,
               round(usdc_amount*1e6)::BIGINT AS cash
        FROM read_parquet(?) WHERE token_asset_id IN (?, ?)
    """, [START, yes, str(path), yes, no])
    return summarize(db)


def summarize(db):
    db.execute("""
        CREATE OR REPLACE TEMP VIEW pressure AS
        SELECT *, is_yes=buy AS toward_yes, if(buy,cash,q-cash) AS paid FROM tape
        WHERE NOT incoming AND dt>=10 AND dt<60
    """)
    # A passive sale of NO is economically a bid for YES. Check for better queue evidence below 50¢.
    count, through, direct = db.sql("""
        SELECT count(DISTINCT ord_id), countif(q-2*paid>2),
               countif(abs(q-2*paid)<=2 AND NOT (is_yes AND buy))
        FROM pressure WHERE toward_yes AND 2*paid<=q+2
    """).fetchone()
    if (count, through, direct) != (1, 0, 0):
        raise ValueError("The 50-cent order is ambiguous or there is volume below it")
    data = db.sql("""
        SELECT dt, incoming, q, cash, is_yes, buy FROM tape
        WHERE ord_id IN (SELECT ord_id FROM pressure WHERE toward_yes AND abs(q-2*paid)<=2)
    """).fetchall()
    totals = [[0, 0] for _ in range(5)]
    for dt, incoming, q, cash, yes, buy in data:
        if not (yes and buy) or (not incoming and q != 2*cash):
            raise ValueError("Unexpected order direction or passive price")
        if incoming and (dt != 0 or 2*cash >= q):
            raise ValueError("Expected an incoming buy below 50 cents at block second zero")
        bucket = 4 if incoming else sum(dt >= t for t in (0, 10, 60))
        totals[bucket][0] += 1
        totals[bucket][1] += q
    other = db.sql("""
        SELECT count(*), sum(q), sum(paid) FROM pressure
        WHERE NOT toward_yes AND abs(1000*paid-499*q)<=1000
    """).fetchone()
    if other[0] != 1 or other[1] * 499 != other[2] * 1000:
        raise ValueError("Expected one exact opposite fill at 49.9 cents")
    return tuple((n, Decimal(q)/10**6) for n, q in (*totals, other[:2]))


def verify(db, catalog, orders, minute):
    assets = market(db, catalog)
    if quotes(db, minute, assets) != case.BOOK:
        raise ValueError("Quote figures have changed")
    reference = (case.BEFORE, case.OPENING, case.FLOW, case.LATER, case.INCOMING, case.OTHER)
    if executions(db, orders, assets) != reference:
        raise ValueError("Order aggregates have changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("catalog", "orders", "minute"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    check_file(args.catalog, CATALOG)
    check_file(args.orders, TRADES)
    check_file(args.minute, BOOKS)
    import duckdb
    with duckdb.connect(config={"threads": 1}) as db:
        verify(db, args.catalog, args.orders, args.minute)
    print("Verified six quote pairs and six execution groups")


if __name__ == "__main__":
    main()
