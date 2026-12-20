"""Cost saved versus exposure lost after a sharp price drop. All dollars per five shares."""

import argparse
import csv
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from research.waiting import LOT

DATA = Path(__file__).with_name("data")
PANELS = ("reset", "fixed", "rescan")
HEADER = ("panel clock event market side second lag bid_change ask_change attempted "
          "now now_update wait wait_update sale endpoint").split()
LAGS = range(1, 6)


def load(data=DATA):
    with (data / "waiting_hours.csv").open(encoding="utf-8", newline="") as f:
        clocks = {r["clock"]: r for r in csv.DictReader(f) if r["sample"] != "reference"}
    with (data / "price_breaks.csv").open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != HEADER:
            raise ValueError("unexpected columns")
        rows = list(reader)
    seen = defaultdict(set)
    stable = {}
    for r in rows:
        hour = clocks[r["clock"]]
        r["day"] = hour["date"]
        key = r["panel"], r["event"]
        lag = int(r["lag"])
        if key[0] not in PANELS or key[1] not in hour["events"].split() or lag in seen[key]:
            raise ValueError("unexpected or duplicate event")
        seen[key].add(lag)
        same = tuple(r[k] for k in HEADER[:6] + HEADER[7:10] + ["endpoint"])
        if stable.setdefault(key, same) != same:
            raise ValueError("the signal changed with delivery time")
        for k in ("now", "wait", "sale"):
            r[k] = Decimal(r[k])
            if not 0 <= r[k] <= LOT:
                raise ValueError("invalid amount")
        if r["side"] not in ("0", "1") or r["endpoint"] not in ("", "0", "1"):
            raise ValueError("invalid side or endpoint")
        if any(r[k] not in ("0", "1") for k in ("attempted", "now_update", "wait_update")):
            raise ValueError("invalid flag")
        if any(r[k + "_update"] == "1" and not r[k] for k in ("now", "wait")):
            raise ValueError("size update without a purchase")
        if not 300 <= int(r["second"]) <= 3300 or bool(r["bid_change"]) != bool(r["ask_change"]):
            raise ValueError("invalid clock or partial mark")
        if (r["wait"] and r["attempted"] != "1") or (r["sale"] and not (r["now"] or r["wait"])):
            raise ValueError("missing attempt or inventory")
    if {k[0] for k in seen} != set(PANELS) or any(group != set(LAGS) for group in seen.values()):
        raise ValueError("incomplete delay grid")
    for panel, event in seen:
        if panel in ("reset", "fixed"):
            pair = [stable.get((k, event)) for k in ("reset", "fixed")]
            if None in pair or pair[0][1:6] != pair[1][1:6] or pair[0][-1] != pair[1][-1]:
                raise ValueError("fixed signal differs from original")
    return rows, {v["date"] for v in clocks.values()}


def difference(row, sell=False):
    """Paired waiting advantage. An unknown outcome must agree across both paths."""
    a, b = row["now"], row["wait"]
    proceeds = row["sale"] if sell else 0
    values = [proceeds] if proceeds else [LOT * int(y) for y in row["endpoint"] or "01"]
    results = [a - b + (bool(b) - bool(a)) * p for p in values]
    return min(results), max(results)


def summarize(rows, days, sell=False):
    count = Counter(r["day"] for r in rows)
    low = high = dlow = dhigh = Decimal(0)
    for row in rows:
        lo, hi = difference(row, sell)
        low += lo
        high += hi
        dlow += Decimal(lo) / count[row["day"]]
        dhigh += Decimal(hi) / count[row["day"]]
    return low, high, dlow / len(days), dhigh / len(days)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", action="store_true", help="one-second delivery, hold to endpoint")
    parser.add_argument("--panel", choices=PANELS, help="show one book assumption in detail")
    args = parser.parse_args()
    rows, days = load()
    if not args.panel and not args.events:
        print("Hold to endpoint, Wait minus Now in USD (same delivery delay for both)")
        print("Delay | " + " | ".join(PANELS))
        for lag in LAGS:
            line = []
            for panel in PANELS:
                group = [r for r in rows if r["panel"] == panel and int(r["lag"]) == lag]
                a, b, _, _ = summarize(group, days)
                line.append(f"{a:.4f}" if a == b else f"[{a:.4f}, {b:.4f}]")
            print(f"{lag}s | " + " | ".join(line))
        print()
    selected = args.panel or "rescan"
    print(f"Detail for {selected}")
    rows = [r for r in rows if r["panel"] == selected]
    base = [r for r in rows if r["lag"] == "1"]
    if args.events:
        print("clock event now wait endpoint wait-minus-now (USD)")
        for r in base:
            lo, hi = difference(r)
            print(r["clock"], r["event"], f"{r['now']:.6f}", f"{r['wait']:.6f}",
                  r["endpoint"] or "?", f"{lo:.6f}", f"{hi:.6f}")
        return
    marked = [r for r in base if r["bid_change"]]
    bid = [int(r["bid_change"]) for r in marked]
    ask = [int(r["ask_change"]) for r in marked]
    print(f"{len(base)} events on {len({r['day'] for r in base})}/{len(days)} dates")
    print(f"One minute: {len(marked)} marks, {sum(x > 0 for x in bid)} higher bid(s), "
          f"{sum(x + y > 0 for x, y in zip(bid, ask))} higher midpoints")
    print("Delivery | both now-only wait-only neither | debit saved | paired USD | equal-date USD")
    for k in LAGS:
        panel = [r for r in rows if int(r["lag"]) == k]
        counts = Counter((bool(r["now"]), bool(r["wait"])) for r in panel)
        diff = sum(r["now"] - r["wait"] for r in panel)
        a, b, c, d = summarize(panel, days)
        print(f"{k}s | {counts[1,1]} {counts[1,0]} {counts[0,1]} {counts[0,0]} "
              f"| {diff:.6f} | [{a:.6f}, {b:.6f}] | [{c:.6f}, {d:.6f}]")
    common = sum(r["now"] - r["wait"] for r in base if r["now"] and r["wait"])
    print(f"1s common savings: {common:.6f}")
    for key in ("now", "wait"):
        bought = [r for r in base if r[key]]
        closed = [r for r in bought if r["sale"]]
        pnl = sum(r["sale"] - r[key] for r in closed)
        risk = sum(r[key] for r in bought if not r["sale"])
        fresh = sum(int(r[key + "_update"]) for r in bought)
        print(f"{key}: {len(bought)} arrivals ({fresh} updated), {len(closed)} sales, "
              f"closed P&L {pnl:.6f}, remaining cost {risk:.6f}")
    lo, hi, _, _ = summarize(base, days, sell=True)
    print(f"1s with a sale attempt at +60s, hold any remainder: [{lo:.6f}, {hi:.6f}]")


if __name__ == "__main__":
    main()
