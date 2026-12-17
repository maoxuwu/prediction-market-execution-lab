"""Sensitivity of thin-minus-thick rates to including both sides of uncertain quotes."""
import argparse
import csv
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

DATA = Path(__file__).with_name("data") / "quote_checks.csv"
Pair = tuple[int, int]  # 0 less than a share at bid, 1 meets threshold, 2 also has a lower leg
STATUS = {"no_price", "other_price", "no_size", "one_size", "other_size", "agree"}


def load():
    seen = set()
    with DATA.open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        if next(rows) != ["day", "status", "thin", "thick", "pairs"]:
            raise ValueError("Unexpected table layout")
        for day, status, thin, thick, count in rows:
            pair = (int(thin), int(thick))
            key = day, status, pair
            if (key in seen or status not in STATUS or int(count) <= 0
                    or any(v not in range(3) for v in pair)):
                raise ValueError("Invalid quote count")
            seen.add(key)
            yield day, status, pair, int(count)


def split(rows, require_size):
    groups = defaultdict(Counter)
    for _, status, pair, count in rows:
        if status == "no_price" or (require_size and status in ("no_size", "one_size")):
            group = "unknown"
        elif status == "other_price" or (require_size and status == "other_size"):
            group = "different"
        else:
            group = "agree"
        groups[group][pair] += count
    return groups["agree"], groups["unknown"], groups["different"]


def rates(rows: Counter[Pair], metric):
    if metric not in ("at", "joint", "conditional"):
        raise ValueError("Unknown metric")
    sides = []
    for i in (0, 1):
        at = sum(n for pair, n in rows.items() if pair[i] > 0)
        joint = sum(n for pair, n in rows.items() if pair[i] == 2)
        denom = at if metric == "conditional" else rows.total()
        if denom == 0:
            raise ValueError("No fixed denominator")
        sides.append(Fraction(at if metric == "at" else joint, denom))
    return tuple(sides)


def largest(fixed: Counter[Pair], unknown: Counter[Pair], metric):
    """Maximize thin minus thick. Inclusion is a single decision for both sides."""
    left, right = rates(fixed, metric)
    if metric != "conditional":
        level = 1 if metric == "at" else 2
        signs = Counter()
        for (a, b), n in unknown.items():
            signs[int(a >= level) - int(b >= level)] += n
        # Every +1 helps. Include zeroes only to dilute a remaining negative difference.
        numerator = (left - right) * fixed.total() + signs[1]
        return numerator / (fixed.total() + signs[1] + (signs[0] if numerator < 0 else 0))

    # Improvements on one side that cannot hurt the other are always safe to take.
    chosen = fixed.copy()
    for pair in ((2, 0), (0, 1), (2, 1)):
        chosen[pair] += unknown[pair]
    a, b = rates(chosen, metric)
    na, nb = (sum(n for pair, n in chosen.items() if pair[i]) for i in (0, 1))
    # Ties (2,2) and (1,1) can favor either side because the denominators differ.
    return max((a * na + hits) / (na + hits + misses) - (b * nb + hits) / (nb + hits + misses)
               for hits in range(unknown[2, 2] + 1)
               for misses in range(unknown[1, 1] + 1))


def bounds(fixed, unknown, metric):
    def swap(rows):
        return Counter({(b, a): n for (a, b), n in rows.items()})

    return -largest(swap(fixed), swap(unknown), metric), largest(fixed, unknown, metric)


def main():
    data = list(load())
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--omit", choices=sorted({r[0] for r in data}))
    args = cli.parse_args()
    rows = [r for r in data if r[0] != args.omit]
    for strict in (False, True):
        fixed, unknown, excluded = split(rows, strict)
        title = "Prices and quantities" if strict else "Prices"
        print(f"{title} | agree {fixed.total():,}, unknown {unknown.total():,}, differ {excluded.total():,}")
        for metric in ("at", "joint", "conditional"):
            a, b = rates(fixed, metric)
            lo, hi = bounds(fixed, unknown, metric)
            print(f"  {metric:12} {float(a):7.2%} vs {float(b):7.2%}  "
                  f"gap {float(a-b)*100:+6.2f} pp  [{float(lo)*100:+.2f}, {float(hi)*100:+.2f}]")


if __name__ == "__main__":
    main()
