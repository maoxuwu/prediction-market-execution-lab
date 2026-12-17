"""Rebuild aggregate fee checks from the five local OrderFilled files and catalog."""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

from .match_fees import DAYS, HEADER, fee, truncate
from .rebuild_fill_order import passive
from .rebuild_repeat_fills import SOURCES, catalog, ingest


def flags(db, path):
    """Read one bit per matched log. The pinned ingest checks the source digest first."""
    data = db.execute("""
        SELECT block_no, log_no, NOT regexp_full_match(lower(builder), '0x0{64}'),
               regexp_full_match(lower(builder), '0x[0-9a-f]{64}')
               AND abs(fee_usdc * 1e6 - tape.fee) < 0.01
          FROM tape JOIN read_parquet(?)
            ON block_no = split_part(id, '_', 2)::BIGINT AND log_no = split_part(id, '_', 3)::INTEGER
    """, [str(path)]).fetchall()
    found = {(b, i): flag for b, i, flag, ok in data if ok}
    if len(found) != len(data) or len(data) != db.sql("SELECT count(*) FROM tape").fetchone()[0]:
        raise ValueError("Missing or ambiguous builder flag or fee")
    return found


def record(out, paid, estimate):
    out["records"] += 1
    out["fee"] += paid
    out["positive"] += paid > 0
    out["estimate"] += estimate
    out["exact"] += paid == estimate
    out["above"] += paid > estimate
    out["below"] += paid < estimate


def compare(out, size, cash, paid, parts):
    """parts are (size, cash) pairs expressed in the incoming token."""
    total = sum(u for q, u in parts)
    if sum(q for q, u in parts) != size or abs(total - cash) > 1:
        raise ValueError("Unbalanced principal")
    at_mean = fee(size, cash)
    by_level = sum(fee(q, u) for q, u in parts)
    record(out, paid, truncate(at_mean))
    out["exact_05"] += truncate(fee(size, cash, 5)) == paid
    out["exact_levels"] += truncate(by_level) == paid
    out["off_by_one"] += total != cash
    gap = truncate(at_mean) - truncate(by_level)
    out["additional"] += gap
    out["largest"] = max(out["largest"], gap)
    if total == cash and at_mean - by_level > 100:
        out["disputed"] += 1
        out["closer_mean"] += abs(at_mean - paid) < abs(by_level - paid)
        out["closer_levels"] += abs(at_mean - paid) > abs(by_level - paid)


def summarize(db, day, tags):
    data = db.sql("""
        SELECT t, block_no, log_no, market, asset, if(buy, 'buy', 'sell'),
               id0, q, u, incoming, valid_id, fee
          FROM tape JOIN assets USING (market, yn)
         ORDER BY block_no, log_no
    """).fetchall()
    if set(tags) != {(r[1], r[2]) for r in data} or any(type(x) is not bool for x in tags.values()):
        raise ValueError("Flag mismatch")
    baskets = defaultdict(list)
    for leg in passive(row[:-1] for row in data):
        baskets[leg.block, leg.summary].append(leg)
    totals = defaultdict(Counter)
    for _, b, i, _, asset, _, _, q, cash, incoming, _, paid in data:
        flag = int(tags[b, i])
        if not incoming:
            record(totals["maker", flag], paid, 0)
            continue
        parts = [(r.quantity, r.cash if asset == r.token else r.quantity - r.cash)
                 for r in baskets.pop((b, i))]
        compare(totals["incoming", flag], q, cash, paid, parts)
    for (role, flag), out in sorted(totals.items()):
        yield [day, role, flag] + [out[k] for k in HEADER[3:]]


def main():
    import duckdb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path, help="new CSV file")
    args = parser.parse_args()
    rows = []
    with duckdb.connect(config={"threads": 1, "autoinstall_known_extensions": False}) as db:
        catalog(db, args.folder / "markets.parquet")
        for day in DAYS:
            path = args.folder / SOURCES["partitions"][day]["file"]
            ingest(db, day, path)
            rows.extend(summarize(db, day, flags(db, path)))
    with args.output.open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)


if __name__ == "__main__":
    main()
