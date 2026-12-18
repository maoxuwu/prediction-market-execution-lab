"""Optional rebuild from local, pinned public files. See research/data/README.md.

No downloads. The default study needs only the standard library. Rebuilding the
hour files also needs PyArrow. The parser below is specific to these revisions.
"""
import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .runoff import MARKETS, TIMES, TOKENS

ORIGIN = 1782075600
CATALOG = "1a5e24e40d7f710a7e4a5e31fc8f1883d0b5e6f6c7db16552929e80c9d6f4a13"
HOURS = {
    20: "04e1c4d45c2a8fdab246ab0888bd43f6fbd61f588cbad96143edb14f18b8bd62",
    21: "784ef07304dd0e87a196d6bc96e4ed200f714ecfa7734baeb83bcca02afcaf5d",
    22: "b4025ac4eb50579e1a97c39d6111f36462162898fc284c27aa9a5313a113428d",
}
EDIT_ROOT = "720b229c4bb83f8ca3ce6bd18709cb7e7019e5e592c75da574561f3b981537ee"


def verify(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f"Unexpected archive version: {path.name}")
    return path


def report(source):
    fields = {}
    for key, value in re.findall(r"(?m)^\| *(\w+) *= *([^\n]*)$", source.split("\n}}", 1)[0]):
        fields[key] = value.strip("' ")
    if "Espriella" not in fields["candidate1"] or "Cepeda" not in fields["candidate2"]:
        raise ValueError("Candidate mapping changed")
    try:
        a, b = (int(fields[f"popular_vote{i}"].replace(",", "")) for i in (1, 2))
        x, y = (float(fields[f"percentage{i}"].strip("%")) for i in (1, 2))
        progress = round(float(fields["reporting"].strip("%")) * 100)
    except (KeyError, ValueError):
        return 0, 0, 0
    if (min(a, b, x, y) <= 0 or not 0 < progress <= 10000
            or abs(a / (a + b) - x / (x + y)) > .005):
        return 0, 0, 0
    return a + b, a - b, progress


def edits(folder):
    records = {}
    for path in sorted(folder.glob("en-v*.json")):
        page, = json.loads(path.read_bytes())["query"]["pages"]
        if page["pageid"] != 79603998:
            raise ValueError("Unexpected article")
        for item in page["revisions"]:
            stamp = item["timestamp"]
            t = int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()) - ORIGIN
            if not 0 <= t < 7200:
                continue
            source = item["slots"]["main"]["content"]
            digest = hashlib.sha1(source.encode()).hexdigest()
            if item["sha1"] != digest or t in records:
                raise ValueError("Changed or duplicate revision")
            key = item["revid"]
            records[t] = (f"{key} {stamp} {digest}\n", key, report(source))
    root = "".join(records[t][0] for t in sorted(records))
    if hashlib.sha256(root.encode()).hexdigest() != EDIT_ROOT:
        raise ValueError("Incomplete edition history")
    yield ["second", "revision", "votes", "lead", "progress_bp"]
    prior = (0, 0, 0)
    for t in sorted(records):
        _, key, state = records[t]
        if prior != state:
            yield [t, key, *state]
            prior = state


def registry(catalog):
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    ids = dict(zip(("569366", "569368", "2446677", "2446678", "2446679", "2446680", "2446681"), MARKETS))
    data = pq.ParquetFile(verify(catalog, CATALOG))
    mapping = {}
    for batch in data.iter_batches(columns=["market_id", "condition_id", "outcomes", "clob_token_ids"]):
        for r in batch.filter(pc.is_in(batch["market_id"], value_set=pa.array(list(ids)))).to_pylist():
            if r["outcomes"] != ["Yes", "No"] or len(r["clob_token_ids"]) != 2:
                raise ValueError("Unexpected token order")
            condition = ("0x" + r["condition_id"]).encode()
            mapping[condition] = {token: (ids[r["market_id"]], side)
                                  for token, side in zip(r["clob_token_ids"], ("YES", "NO"))}
    if {key for sides in mapping.values() for key in sides.values()} != set(TOKENS):
        raise ValueError("Incomplete market mapping")
    return mapping


def project(source, mapping, events):
    """Retain native row order at equal millisecond receipts, then sort stably."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    data = pq.ParquetFile(source)
    needles = pa.array(list(mapping), type=data.schema_arrow.field("market").type)
    fields = ["market", "asset_id", "event_type", "timestamp_received", "timestamp",
              "bids", "asks", "price", "size", "side", "best_bid", "best_ask"]
    for group in range(data.num_row_groups):
        markets = data.read_row_group(group, columns=["market"])["market"]
        indices = pc.indices_nonzero(pc.is_in(markets, value_set=needles))
        if not len(indices):
            continue
        batch = data.read_row_group(group, columns=fields).take(indices)
        for name in ("timestamp_received", "timestamp"):
            batch = batch.set_column(batch.column_names.index(name), name, batch[name].cast(pa.int64()))
        for r in batch.to_pylist():
            key = mapping[r.pop("market")][r.pop("asset_id")]
            if r["event_type"] not in ("book", "price_change"):
                continue
            received = r.pop("timestamp_received")
            if r.pop("timestamp") > received:
                raise ValueError("Event clock ahead of receipt")
            events[key].append((received - ORIGIN * 1000, r))


def scaled(x, scale=10000):
    y = Decimal(x) * scale
    if int(y) != y or y < 0:
        raise ValueError("Unexpected price or size precision")
    return int(y)


def states(rows):
    bids, asks = {}, {}
    full = latest = None
    pos = 0
    rows.sort(key=lambda r: r[0])
    for cutoff in (t + delta for t in TIMES for delta in (-1, 1)):
        while pos < len(rows) and rows[pos][0] < cutoff * 1000:
            latest, event = rows[pos]
            pos += 1
            if event["event_type"] == "book":
                full = latest
                bids = {scaled(p): scaled(q, 10**6) for p, q in json.loads(event["bids"])}
                asks = {scaled(p): scaled(q, 10**6) for p, q in json.loads(event["asks"])}
                touch = max(bids, default=0), min(asks, default=10000)
            else:
                side = {"BUY": bids, "SELL": asks}[event["side"]]
                p = scaled(event["price"])
                if event["size"]:
                    side[p] = scaled(event["size"], 10**6)
                else:
                    side.pop(p, None)
                touch = scaled(event["best_bid"]), scaled(event["best_ask"])
        if (full is None or cutoff * 1000 - latest > 60000 or not asks or not bids
                or not 0 < max(bids) < min(asks) < 10000 or touch != (max(bids), min(asks))):
            yield None
            continue
        left = 50_000_000
        depth = []
        for p in sorted(asks):
            q = min(left, asks[p])
            depth.append(f"{p}:{q}")
            left -= q
            if not left:
                break
        yield cutoff * 1000 - latest, cutoff * 1000 - full, *touch, " ".join(depth)


def panel(events):
    yield ["second", "market", "side", "age_ms", "seed_age_ms", "bid", "ask", "arrival"]
    streams = {k: states(events[k]) for k in TOKENS}
    for t in TIMES:
        for key in TOKENS:
            q, a = next(streams[key]), next(streams[key])
            yield [t, *key, *(q[:4] if q else [""] * 4), a[-1] if a else ""]


def write(path, data):
    with path.open("x", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    mapping = registry(args.source / "markets_full.parquet")
    events = defaultdict(list)
    for hour, digest in HOURS.items():
        name = f"polymarket_orderbook_2026-06-21T{hour}.parquet"
        project(verify(args.source / name, digest), mapping, events)
    args.output.mkdir()
    write(args.output / "runoff-books.csv", panel(events))
    write(args.output / "runoff-news.csv", edits(args.source))


if __name__ == "__main__":
    main()
