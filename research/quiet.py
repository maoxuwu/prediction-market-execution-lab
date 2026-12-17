"""Audit a historical comparison that accidentally selects the outcome it measures."""
import argparse
import csv
from collections import Counter
from fractions import Fraction
from pathlib import Path

DATA = Path(__file__).with_name("data") / "quiet.csv"
CHECKS = range(900, 17100, 300)


def find_control(active, base, earliest, length):
    """Each member of active starts a bucket with at least one qualifying trade."""
    if length < 1 or not length <= earliest <= base:
        raise ValueError("Incomplete history")
    for j in range(base, earliest - 1, -1):
        if all(t not in active for t in range(j - length, j)):
            return j
    return None


def iid_risk(p, length, extra):
    """Exact probability of a match and probability of activity given a match.

    The search checks extra + 1 starting points. Track runs of zeroes shorter
    than length. A first completed run makes a control available.
    """
    if not 0 <= p < 1 or length < 1 or extra < 0:
        raise ValueError("Invalid Bernoulli model or empty search")
    p = Fraction(p)
    runs = [1] + [0] * (length - 1)
    for _ in range(length + extra):
        runs = [p * sum(runs)] + [(1 - p) * x for x in runs[:-1]]
    matched = 1 - sum(runs)
    return matched, 1 - (1 - p) ** (length + 1) / matched


def panel():
    totals = Counter()
    seen = set()
    with DATA.open(encoding="utf-8", newline="") as src:
        for row in csv.DictReader(src):
            day, race = row["day"], int(row["race"])
            markets = int(row["markets"])
            slots = tuple(map(int, row["buckets"].split()))
            key = day, race, slots
            if (key in seen or markets <= 0 or race <= 0 or tuple(sorted(set(slots))) != slots
                    or any(not 0 <= t < 3420 for t in slots)):
                raise ValueError("Invalid activity series")
            seen.add(key)
            totals[day, race] += markets
            yield day, race, markets, slots
    if sum(totals.values()) != 2839 or len(totals) != 160:
        raise ValueError("Unexpected calendar")


def measure(slots, step=10, length=5):
    if step not in (5, 10, 30) or not 1 <= length <= 10:
        raise ValueError("Use 5, 10 or 30 seconds and 1 to 10 prior buckets")
    active = {t * 5 // step for t in slots}
    counts = Counter(checks=len(CHECKS))
    for second in CHECKS:
        now, base = second // step, (second - 120) // step
        if any(t in active for t in range(now - length, now)):
            continue
        chosen = find_control(active, base, (second - 600) // step, length)
        mode = "missing" if chosen is None else "fixed" if chosen == base else "back"
        counts[mode] += 1
        counts[mode + "_now"] += int(now in active)
        if chosen is not None:
            counts[mode + "_base"] += int(base in active)
            counts[mode + "_chosen"] += int(chosen in active)
    return counts


def study(step=10, length=5, traded_only=False, omit=None):
    total = Counter()
    for day, _, markets, slots in panel():
        if day != omit and (slots or not traded_only):
            row = measure(slots, step, length)
            total.update({k: v * markets for k, v in row.items()})
    return total


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--step", type=int, choices=(5, 10, 30), default=10)
    cli.add_argument("--length", type=int, choices=range(1, 11), default=5)
    cli.add_argument("--traded-only", action="store_true", help="Retrospective sensitivity check")
    cli.add_argument("--omit", choices=sorted({r[0] for r in panel()}))
    args = cli.parse_args()
    c = study(args.step, args.length, args.traded_only, args.omit)
    print(f"{c['checks']:,} checks, {c['missing']:,} quiet with no comparison")
    print("Control            Pairs     Now    120s ago   Chosen")
    for label, keys in (("Already quiet", ["fixed"]), ("Searched back", ["back"]),
                        ("All matched", ["fixed", "back"])):
        n, now, base, chosen = [sum(c[k + col] for k in keys)
                                for col in ("", "_now", "_base", "_chosen")]
        print(f"{label:15} {n:8,} {now:7,} {base:11,} {chosen:8,}")
    if args.step * args.length >= 120:
        print("Warning: the current quiet period forces the 120s bucket to be inactive.")


if __name__ == "__main__":
    main()
