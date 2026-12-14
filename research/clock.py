"""Measure clock leakage on archived Lucyd testnet books. No external dependencies."""

import argparse
import csv
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from .archive import Snapshot
from .logging import diagnostics
from .study import summary
from .sweep import compare, cost, take, volume

PILOT = "2026-12-01"
PANELS = {
    PILOT: "dbb45a22fb5f4c29bd29875fe467acf1c92d6358ead86d7cadc0d35f09dd8b53",
    "2026-12-08": "4277796387dafeb2e065b88c3abe609843cd2e224693edd23ab6cd1d84b072bd",
}
LAGS = (0, 250, 1000, 3000, 5000)


def panel(side, day=PILOT):
    digest = PANELS[day]
    csv_path = Path(__file__).with_name("data") / f"lucyd-{day.replace('-', '')}.csv"
    if sha256(csv_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
        raise ValueError("the clock panel changed")
    result = [{} for _ in range(96)]
    with csv_path.open(encoding="ascii", newline="") as stream:
        for row in csv.DictReader(stream):
            ms = int(row["offset_ms"])
            bid = row[f"{side}_bid"]
            tiers = (x.split(":") for x in row[f"{side}_asks"].split())
            asks = tuple((D(p) / 400, D(q) / 1_000_000) for p, q in tiers)
            locked = bool(bid and asks and D(bid) / 400 >= asks[0][0])
            book = Snapshot(ms * 1000, "crossed") if locked else Snapshot(ms * 1000, "ok", asks)
            result[int(row["slot"])][ms] = book
    return result


def pick(tape, target_ms, mode="exact"):
    """Use only the scheduled cutoffs in the derived panel, preserving actual receipt times."""
    if mode == "exact":
        cutoff = target_ms
    elif mode == "floor" and target_ms % 1000 == 0:
        cutoff = target_ms + 999  # deliberately unsafe control
    elif mode == "closed" and target_ms % 1000 == 0:
        cutoff = target_ms - 1
    else:
        raise ValueError("unsupported clock")
    stamp = max((ms for ms in tape if ms <= cutoff), default=None)
    if stamp is None:
        return Snapshot(None, "no_prior")
    recorded = stamp // 1000 * 1000 if mode == "floor" else stamp
    if target_ms - recorded > 2000:
        return Snapshot(stamp * 1000, "stale")
    return tape[stamp]


def path(tape, lag=3000, mode="exact"):
    if lag not in LAGS or (mode != "exact" and lag != 3000):
        raise ValueError("the panel only covers the scheduled clock queries")
    return compare(pick(tape, 0, mode), pick(tape, lag, mode))


def audit(tapes, mode):
    both = [(path(t), path(t, mode=mode)) for t in tapes]
    decisions = [(p.request, q.request) for p, q in both if p.request and q.request]
    pairs = [(p, q) for p, q in both if p.paired and q.paired]

    def timing(field, at):
        stamps = [getattr(q, field).stamp for _, q in both]
        future = [t // 1000 - at for t in stamps if t is not None and t > at * 1000]
        return {
            "future": len(future), "median_ms_ahead": median(future) if future else None,
            "max_ms_ahead": max(future, default=None),
            "status_changes": sum(getattr(p, field).status != getattr(q, field).status for p, q in both),
        }

    def fixed(p, q):
        sizes = p.request.small, p.request.large
        return tuple(take(q.arrival.asks, size, p.request.limit) for size in sizes)

    return {
        "rounds": len(tapes), "decision": timing("decision", 0), "arrival": timing("arrival", 3000),
        "valid_decisions_both": len(decisions),
        "limit_changed": sum(p.limit != q.limit for p, q in decisions),
        "size_changed": sum((p.small, p.large) != (q.small, q.large) for p, q in decisions),
        "plan_changed": sum(p != q for p, q in decisions),
        "valid_pairs_both": len(pairs),
        "vector_changed": sum((p.small, p.large) != (q.small, q.large) for p, q in pairs),
        "vector_changed_fixed_plan": sum((p.small, p.large) != fixed(p, q) for p, q in pairs),
    }


def results(side, day=PILOT):
    tapes = panel(side, day)
    available = {str(lag): [path(t, lag) for t in tapes] for lag in LAGS}
    common = [i for i in range(len(tapes)) if all(paths[i].comparable for paths in available.values())]
    return {
        "floor": audit(tapes, "floor"), "closed": audit(tapes, "closed"),
        "lag_ms": {k: summary(v) for k, v in available.items()},
        "same_rounds": {k: summary([v[i] for i in common]) for k, v in available.items()},
        "logging": diagnostics(available["3000"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", choices=PANELS, default=PILOT)
    parser.add_argument("--json", action="store_true", help="include lag and logging diagnostics")
    args = parser.parse_args()
    source = f"Lucyd testnet | https://lucyd.trade/data | CC BY 4.0 | Derived {args.day} BTC 15m panel"
    data = {s: results(s, args.day) for s in ("a", "b")}
    if args.json:
        print(json.dumps({"source": source, **data}, indent=2, default=str, sort_keys=True))
        return
    print(source)
    if args.day == PILOT:
        sample = panel("a")[3]
        print("Slot 3, outcome A | Two separate requests with budgets 10 and 50")
        for mode in ("exact", "floor"):
            p = path(sample, mode=mode)
            print(f"{mode:6}  receipt {p.decision.stamp // 1000:+} ms  limit {p.request.limit:.4f}"
                  f"  requested {p.request.small} / {p.request.large}")
        p = path(sample)
        print(f"Exact clock at 3 s | {volume(p.large) - volume(p.small)} extra displayed shares"
              f" cost {cost(p.large) - cost(p.small):.2f} before fees")
        print()
    print("Future picks use all rounds. Changes require valid observations on both clocks.")
    print("Side  Clock    Future decisions   Size changes    Changed sweeps   Fixed-plan changes")
    for side, stats in data.items():
        for key in ("floor", "closed"):
            r = stats[key]
            print(f"{side:>3}   {key:7}  {r['decision']['future']:>5}/{r['rounds']}"
                  f"          {r['size_changed']:>5}/{r['valid_decisions_both']}"
                  f"          {r['vector_changed']:>5}/{r['valid_pairs_both']}"
                  f"             {r['vector_changed_fixed_plan']:>5}/{r['valid_pairs_both']}")
    r = data["a"]["lag_ms"]["3000"]
    print(f"Outcome A at 3 s | {r['evaluable']} of {r['known_expansions']} expansions evaluable,"
          f" {r['none']} zero, {r['partial']} partial, {r['full']} full")
    for side, stats in data.items():
        common = stats["same_rounds"]
        log = stats["logging"]["cost_by_extra_tiers"]
        print(f"{side.upper()} | Same {common['3000']['evaluable']} rounds at 1 / 3 / 5 seconds")
        for key in ("mean_retention", "volume_retention"):
            print(key, " / ".join(f"{common[k][key]:.2%}" for k in ("1000", "3000", "5000")))
        reduction = 1 - log[2]["width"] / log[0]["width"]
        print(f"Two extra tiers reduce total cost interval width by {reduction:.2%}")


if __name__ == "__main__":
    main()
