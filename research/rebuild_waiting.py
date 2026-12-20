"""Regenerate aggregate cells from pinned local files, one UTC hour at a time."""

import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from research import waiting_size
from research.rebuild_farrer import digest
from research.waiting import CHECKS, DATA, HEADER, total
from research.waiting_book import Book, Update, bucket, experiment

INDEX = DATA.with_name("waiting_hours.csv")
CATALOG = "1a5e24e40d7f710a7e4a5e31fc8f1883d0b5e6f6c7db16552929e80c9d6f4a13"
FIELDS = "timestamp timestamp_received asset_id event_type best_bid best_ask side price size".split()


def selected(file, keys, column, fields):
    """Scan every row group, including groups with no selected updates."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    reader = pq.ParquetFile(file, pre_buffer=False)
    wanted = pa.array(list(keys), type=reader.schema_arrow.field(column).type)
    for i in range(reader.num_row_groups):
        ids = reader.read_row_group(i, columns=[column], use_threads=False).column(0)
        take = pc.indices_nonzero(pc.is_in(ids, value_set=wanted))
        if len(take):
            yield reader.read_row_group(i, columns=fields, use_threads=False).take(take)


def catalog(path, hours):
    if digest(path).hex() != CATALOG:
        raise ValueError("wrong markets_full.parquet")
    fields = "market_id event_id created_at end_date condition_id outcomes clob_token_ids".split()
    keys = {s for h in hours for s in h["events"].split()}
    by_event = defaultdict(list)
    for table in selected(path, keys, "event_id", fields):
        for r in table.to_pylist():
            if r["outcomes"] == ["Yes", "No"]:
                by_event[r["event_id"]].append(r)
    return by_event


def utc(text):
    if len(text) == 14 and text.endswith("Z"):
        text = text[:-1] + ":00Z"
    # Some catalogue times omit trailing zeroes in the fractional second.
    # Python 3.10's fromisoformat expects three or six digits.
    if text.endswith("Z") and "." in text:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("timezone required")
    return value.astimezone(timezone.utc)


def roster(events, hour):
    primary = hour["sample"] == "primary"
    deadline = utc(hour["date"] + "T00:00Z" if primary else hour["utc"] + "Z")
    contracts = {}
    for key in hour["events"].split():
        pool = [r for r in events[key] if utc(r["created_at"]) < deadline]
        if primary:
            pool = [r for r in pool if r["end_date"][:10] == hour["date"]]
        candidates = sorted(pool, key=lambda r: int(r["market_id"]))
        if not candidates:
            raise ValueError("unmatched event")
        for r in (candidates if primary else candidates[:32]):
            yes, no = r["clob_token_ids"]
            market = ("0x" + r["condition_id"].removeprefix("0x")).encode()
            if market in contracts or yes == no:
                raise ValueError("ambiguous contract")
            contracts[market] = (int(r["market_id"]), yes, no)
    if len(contracts) != int(hour["contracts"]):
        raise ValueError("different contract count")
    return contracts


def scale(value, multiplier):
    if value is None:
        return None
    v = value * multiplier
    if v != int(v):
        raise ValueError("unexpected precision")
    return int(v)


def updates(table, base, contracts, snapshot=None):
    import pyarrow as pa

    for name in ("timestamp", "timestamp_received"):
        if table.schema.field(name).type.unit != "ms":
            raise ValueError("wrong archive clock")
        table = table.set_column(table.schema.get_field_index(name), name, table[name].cast(pa.int64()))
    for r in table.to_pylist():
        if r["event_type"] not in ("price_change", "book", "tick_size_change"):
            continue
        market, yes, no = contracts[r["market"]]
        if r["asset_id"] not in (yes, no):
            raise ValueError("unknown asset")
        if snapshot and r["event_type"] == "book":
            yield market, snapshot(r, base, r["asset_id"] == yes)
            continue
        yield market, Update(
            r["timestamp"] - base, r["timestamp_received"] - base,
            r["asset_id"] == yes, r["event_type"] == "price_change",
            scale(r["best_bid"], 10000), scale(r["best_ask"], 10000),
            {"BUY": True, "SELL": False}.get(r["side"]),
            scale(r["price"], 10000), scale(r["size"], 1000000),
        )


def survey(events, hour):
    cells = defaultdict(list)
    for rows in events.values():
        book = Book(rows)
        seen = set()
        for cut in range(300_000, 3_300_001, 300_000):
            for age in (30_000, 5_000):
                start = book.at(cut, age)
                if not any(q and 500 <= q.ask <= 9000 and q.enough() for q in start):
                    continue
                views = {s: book.at(cut + 1000 * s, age) for s in (-30, *range(61))}
                for side in (0, 1):
                    grid = {s: pair[side] for s, pair in views.items()}
                    for check in CHECKS:
                        if (age == 5000) != (check == "recent") or (check == "first" and side in seen):
                            continue
                        outcomes = experiment(grid, cut, check)
                        if outcomes is None:
                            continue
                        if check == "first":
                            seen.add(side)
                        group = bucket(grid[0], grid[-30])
                        for plan, result in outcomes.items():
                            key = (hour["sample"], hour["date"], hour["clock"], check, group, plan)
                            cells[key].append(result)
    return {key: total(rows) for key, rows in cells.items()}


def read_hour(path, events, hour, snapshot=None):
    if digest(path).hex() != hour["sha256"]:
        raise ValueError(f"wrong input for {hour['clock']}")
    contracts = roster(events, hour)
    base = int(utc(hour["utc"] + "Z").timestamp()) * 1000
    selected_rows = defaultdict(list)
    columns = ["market", *FIELDS]
    if snapshot:
        columns.extend(["bids", "asks"])
    for table in selected(path, contracts, "market", columns):
        for market, update in updates(table, base, contracts, snapshot):
            selected_rows[market].append(update)
    print(hour["clock"], len(selected_rows), "of", len(contracts), "with messages", file=sys.stderr)
    return selected_rows


def write(cells, dest):
    writer = csv.writer(dest, lineterminator="\n")
    writer.writerow(HEADER)
    for key, stats in sorted(cells.items()):
        writer.writerow([*key, *stats[:6], *(format(x, "f") for pair in stats[6:] for x in pair)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--clock", help="single code in waiting_hours.csv")
    parser.add_argument("--size", action="store_true", help="follow offers with unverified size")
    args = parser.parse_args()
    with INDEX.open(newline="", encoding="utf-8") as f:
        hours = [r for r in csv.DictReader(f) if not args.clock or r["clock"] == args.clock]
    if not hours or len({r["clock"] for r in hours}) != len(hours):
        parser.error("missing or duplicate clock")
    events = catalog(args.folder / "markets_full.parquet", hours)
    cells = {}
    if args.size:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(waiting_size.HEADER)
    for row in hours:
        path = args.folder / f"polymarket_orderbook_{row['utc']}.parquet"
        rows = read_hour(path, events, row)
        if args.size:
            counts = waiting_size.count_hour(rows)
            writer.writerow([row["sample"], row["date"], row["clock"],
                             *(counts[k] for k in waiting_size.COUNTS)])
        else:
            cells.update(survey(rows, row))
    if not args.size:
        write(cells, sys.stdout)


if __name__ == "__main__":
    main()
