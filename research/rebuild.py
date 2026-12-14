"""Derive the small CC BY 4.0 clock panel from the 96 original local Lucyd files."""

import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from itertools import groupby
from math import isfinite
from pathlib import Path
import sys

START = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp()) * 1000
ROUND = 900_000
DECIDE = 780_000
# Exact lookups plus the last observable millisecond before each second boundary.
CUTOFFS = (-1, 0, 250, 999, 1000, 2999, 3000, 3999, 5000)
SOURCES = {
    "2026-12-01": "466db4641ecdcaec19a7f9ad5eacabcba69eaead2e421f80c630b2e23af04f32",
    "2026-12-08": "e7f53c7115049ba1eae7a652bff1c002006a494d2f8a4034ca75efc3146f1f46",
}


def update(state, kind, levels):
    if kind == "snapshot":
        state.clear()
        if levels == [(None, None, None, None)]:
            return
    elif kind != "delta":
        raise ValueError("unknown update type")
    touched = set()
    for asset, side, price, size in levels:
        if price is None or not isfinite(price) or type(size) is not int:
            raise ValueError("invalid price or size")
        tick = round(price * 400)
        key = asset, side, tick
        if not (asset and side in ("bid", "ask") and 0 < tick < 400
                and abs(price * 400 - tick) <= 1e-10 and size >= 0 and key not in touched):
            raise ValueError("invalid or duplicate level")
        touched.add(key)
        if size:
            state[key] = size
        else:
            if kind == "snapshot" or key not in state:
                raise ValueError("unexpected zero or deleting a missing level")
            del state[key]


def quote(state, asset):
    bids = [p for a, side, p in state if a == asset and side == "bid"]
    asks = sorted((p, q) for (a, side, p), q in state.items() if a == asset and side == "ask")
    return max(bids, default=""), " ".join(f"{p}:{q}" for p, q in asks)


def extract(rows, slot, midnight=START):
    """Emit the union of the last complete publications for all scheduled queries."""
    start = midnight + slot * ROUND
    state, assets = {}, []
    stamp, seq = -1, -1
    chosen = {}
    refreshes = 0
    for (time, sequence, kind), group in groupby(rows, key=lambda row: row[:3]):
        if stamp < 0 and (kind != "snapshot" or not start <= time < start + ROUND):
            raise ValueError("missing initial state or wrong slot")
        if time < stamp or sequence < seq or (sequence == seq and kind != "snapshot"):
            raise ValueError("ambiguous publication order")
        levels = [row[3:] for row in group]
        before = state.copy() if stamp >= 0 and kind == "snapshot" else None
        update(state, kind, levels)
        if before is not None:
            refreshes += 1
            if before != state:
                raise ValueError("refresh differs from reconstructed state")
        stamp, seq = time, sequence
        if not assets and state:
            assets = sorted({a for a, _, _ in state})
            if len(assets) != 2 or stamp > start + DECIDE:
                raise ValueError("ambiguous token labels at decision")
        if any(a not in assets for a, _, _ in state):
            raise ValueError("unexpected token")
        offset = time - start - DECIDE
        if offset <= max(CUTOFFS):
            # Keep only candidate publications, then deduplicate by receipt time.
            candidate = offset, state.copy()
            for cutoff in CUTOFFS:
                if offset <= cutoff:
                    chosen[cutoff] = candidate
    if not assets or not chosen:
        raise ValueError("missing observations")
    quotes = dict(chosen.values())
    output = [(slot, ms, *quote(book, assets[0]), *quote(book, assets[1]))
              for ms, book in sorted(quotes.items())]
    return output, refreshes


def rebuild(directory: Path, stream, day: str):
    import duckdb

    files = sorted(directory.glob("*.parquet"))
    if len(files) != 96 or any(c in str(directory.resolve()) for c in "*?["):
        raise ValueError("use a dedicated directory containing all 96 round files")
    manifest = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files)
    if sha256(manifest.encode()).hexdigest() != SOURCES[day]:
        raise ValueError("file set differs from the frozen source manifest")
    midnight = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()) * 1000
    parts, checked = {}, 0
    config = {"threads": 1, "autoload_known_extensions": False, "autoinstall_known_extensions": False}
    with duckdb.connect(":memory:", config=config) as db:
        for path in files:
            rows = db.execute("""
                SELECT epoch_ms(timestamp), state_sequence, kind, asset_id, side, price, size
                FROM read_parquet(?)
            """, [str(path.resolve())]).fetchall()
            slot = (rows[0][0] - midnight) // ROUND
            if not 0 <= slot < 96 or slot in parts:
                raise ValueError("bad round schedule")
            parts[slot], refreshes = extract(rows, slot, midnight)
            checked += refreshes
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["slot", "offset_ms", "a_bid", "a_asks", "b_bid", "b_asks"])
    for k in range(96):
        writer.writerows(parts[k])
    print(f"Checked {checked} refreshes against prior states", file=sys.stderr)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--day", choices=SOURCES, default="2026-12-01")
    args = cli.parse_args()
    rebuild(args.directory, sys.stdout, args.day)
