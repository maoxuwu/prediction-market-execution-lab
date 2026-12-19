"""Optional, pinned PMXT quote audit. Supply three local files. No downloads."""

import json
import sys
from collections import defaultdict
from datetime import datetime
from decimal import Decimal as D
from hashlib import sha256
from itertools import groupby
from pathlib import Path

from research.rebuild_farrer import digest, evidence
from research.seoul import JUNE, LATER, MAY, Quote, available, outcome

# Zero-based row groups for the two assets. SHA-256 of each full file from the V2 index.
INPUTS = (
    ("05-29T09", 49, "fafa659c061e084e8e7140ac09db3d53712cd5e028f0481504146deae60c0ca7"),
    ("05-29T10", 50, "61144f63675ef484e306cd74c62a5dcd4004c4f5374cc8f525d9ebcad2de5a19"),
    ("06-03T03", 51, "2d0e889808a5b69ce42c15a700cb5774b060669789d030d5e2ab279b164370d6"),
)
TOKENS = (
    "5f923151d744b40a1ec4118c633036f2d47abb905721b388fdac7dc7cc278b48",
    "5501c226983a013978e681aa98f174db959e10a92c10d4d07653e90dc7d763b5",
)


def events(reader, groups):
    import pyarrow as pa
    import pyarrow.compute as pc

    cols = "timestamp_received timestamp event_type side price size best_bid best_ask bids asks".split()
    for group in groups:
        ids = reader.read_row_group(group, columns=["asset_id"]).column(0)
        tokens = {
            k: TOKENS.index(h)
            for k in pc.unique(ids).to_pylist()
            if (h := sha256(k.encode()).hexdigest()) in TOKENS
        }
        if set(tokens.values()) != {0, 1}:
            raise ValueError("missing token")
        idx = pc.indices_nonzero(pc.is_in(ids, value_set=pa.array(list(tokens))))
        table = reader.read_row_group(group, columns=cols).take(idx)
        for token, row in zip(ids.take(idx).to_pylist(), table.to_pylist()):
            if row["event_type"] != "last_trade_price":
                yield tokens[token], row


def ms(t):
    return round(t.timestamp() * 1000)


def visible(records, cut):
    sides = defaultdict(list)
    for i, r in records:
        rx, ts = ms(r["timestamp_received"]), ms(r["timestamp"])
        if rx < cut and ts < cut:
            if ts > rx or r["event_type"] not in ("book", "price_change"):
                raise ValueError("clock or message")
            sides[i].append(((rx, ts), r))
    return [sorted(sides[i], key=lambda r: r[0]) for i in (0, 1)]


def depth(rows):
    """May only. Start at the last image. Same-frame changes must agree with that image."""
    anchor = max(k for k, r in rows if r["event_type"] == "book")
    (image,) = [r for k, r in rows if k == anchor and r["event_type"] == "book"]
    book = {}
    for side, field in (("BUY", "bids"), ("SELL", "asks")):
        for p, q in json.loads(image[field]):
            book[side, D(p)] = D(q), anchor[1]
    ts = anchor[1] - 1
    for k, batch in groupby(((k, r) for k, r in rows if k >= anchor), key=lambda row: row[0]):
        if k[1] <= ts:
            raise ValueError("out-of-order source")
        quotes = set()
        ts = k[1]
        for _, r in batch:
            if r["event_type"] == "book":
                continue
            key = r["side"], r["price"]
            prior, stamp = book.get(key, (0, None))
            if (stamp == ts or k == anchor) and prior != r["size"]:
                raise ValueError("conflicting batch")
            book[key] = r["size"], ts
            quotes.add((r["best_bid"], r["best_ask"]))
        bid = max(p for (s, p), (n, _) in book.items() if s == "BUY" and n > 0)
        ask = min(p for (s, p), (n, _) in book.items() if s == "SELL" and n > 0)
        if bid >= ask or quotes and quotes != {(bid, ask)}:
            raise ValueError("unreconciled depth")
    return ts, ask, {k: v for k, v in book.items() if v[0] > 0}


def snapshot(records, cut, full):
    sides = visible(records, cut)
    if full:
        (t, y, a), (u, n, b) = map(depth, sides)
        mirror = {("SELL" if s == "BUY" else "BUY", 1 - p): v for (s, p), v in a.items()}
        if t != u or mirror != b:
            raise ValueError("asset disagreement")

        def age(book, px):
            size, time = book["SELL", px]
            return cut - time if size >= 5 else None

        if (y * 1000) % 1 or (n * 1000) % 1:
            raise ValueError("offer off the mill grid")
        return Quote(int(1000 * y), int(1000 * n), cut - t, age(a, y), age(b, n), True)
    # June only. No initial image in the supplied hour before either cut.
    ticks = defaultdict(list)
    for i, side in enumerate(sides):
        for (rx, ts), r in side:
            if r["event_type"] != "price_change":
                raise ValueError("revisit image availability")
            ticks[i].append(
                (
                    rx,
                    ts,
                    r["side"],
                    int(r["price"] * 10000),
                    int(r["size"] * 1000000),
                    int(r["best_bid"] * 10000),
                    int(r["best_ask"] * 10000),
                )
            )
    if cut % 1000:
        raise ValueError("whole-second cut required")
    frame = evidence(ticks, cut // 1000)
    if frame is None:
        raise ValueError("no complementary quote")
    y, n, age, a, b = frame
    return Quote(y, n, age, a[1] if a and a[0] else None, b[1] if b and b[0] else None, False)


def compare(data):
    left, right, june = data
    for records, t, expected in (
        (left + right, "05-29T10:01:00", MAY),
        (june, "06-03T03:04:37", JUNE),
        (june, "06-03T03:08:37", LATER),
    ):
        base = ms(datetime.fromisoformat("2026-" + t + "+00:00"))
        for lag, q in zip([0, 1, 5] if t.startswith("05") else [0, 1], expected, strict=True):
            actual = snapshot(records, base + 1000 * lag, t.startswith("05"))
            if actual != q:
                raise ValueError((t, lag, actual, q))
        print(t, "UTC", len(expected), "snapshots match")

    # Rebuild every observation, including the last one-second arrival.
    start = ms(datetime.fromisoformat("2026-05-29T10:01:00+00:00"))
    for t in range(241):
        q = snapshot(left + right, start + 1000 * t, True)
        # Using the same quote twice isolates the capacity check at this time.
        y = q.yes if outcome("YES", q, q, strict=False) is not None else None
        if y != available(t) or outcome("NO", q, q, strict=False) is not None:
            raise ValueError((t, "four-minute path"))
    print("241 one-second checks agree with the four availability intervals")


def load(folder):
    import pyarrow.parquet as pq

    for tag, group, h in INPUTS:
        path = folder / f"polymarket_orderbook_2026-{tag}.parquet"
        if digest(path).hex() != h:
            raise ValueError("wrong archive version")
        yield list(events(pq.ParquetFile(path), [group]))


if __name__ == "__main__":
    compare(load(Path(sys.argv[1])))
