"""How well does a fee at the average matched price explain the archive?"""

import csv
from fractions import Fraction
from statistics import mean

from . import exits
from .rebuild_repeat_fills import DATA, DAYS

HEADER = ("day", "role", "builder", "records", "positive", "fee", "estimate", "above",
          "below", "exact", "exact_05", "exact_levels", "disputed", "closer_mean",
          "closer_levels", "additional", "largest", "off_by_one")


def fee(shares, cash, rate=4):
    """Unrounded fee in millionths of a dollar. Both inputs use millionths."""
    if type(shares) is not int or type(cash) is not int or not 0 < cash < shares:
        raise ValueError("Expected positive integer amounts with cash below shares")
    if type(rate) is not int or rate not in (4, 5):
        raise ValueError("Use 4 or 5 for the coefficient in hundredths")
    return Fraction(rate * cash * (shares - cash), 100 * shares)


def truncate(amount):
    """Candidate rounding rule for nonnegative amounts, in microdollars."""
    if amount < 0:
        raise ValueError("Negative fee")
    return 10 * (amount // 10)


def load(path=DATA / "match_fees.csv"):
    rows = {}
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        if tuple(next(reader, [])) != HEADER:
            raise ValueError("Wrong fee columns")
        for raw in reader:
            if len(raw) != len(HEADER) or not all(x.isascii() and x.isdigit() for x in raw[2:]):
                raise ValueError("Invalid fee record")
            day, role = raw[:2]
            a = dict(zip(HEADER[2:], map(int, raw[2:]), strict=True))
            key = day, role, a["builder"]
            n = a["records"]
            if (key in rows or n == 0 or a["positive"] > n
                    or a["above"] + a["below"] + a["exact"] != n
                    or a["closer_mean"] + a["closer_levels"] > a["disputed"]
                    or max(a["disputed"], a["exact_05"], a["exact_levels"], a["off_by_one"]) > n
                    or a["disputed"] + a["off_by_one"] > n
                    or bool(a["positive"]) != bool(a["fee"])
                    or role == "maker" and (a["positive"] != a["above"] or any(
                        a[k] for k in ("estimate", "below", "disputed", "exact_05",
                                       "exact_levels", "additional", "largest", "off_by_one")))):
                raise ValueError("Inconsistent fee counts")
            rows[key] = a
    if set(rows) != {(d, role, b) for d in DAYS for role in ("incoming", "maker") for b in (0, 1)}:
        raise ValueError("Incomplete day, role or builder split")
    return rows


def repriced(parts, buy):
    """Reprice the same displayed basket at 0.04, assuming one incoming summary."""
    cash = sum(mills * hundredths * 10 for mills, hundredths in parts)
    q = sum(hundredths * 10_000 for _, hundredths in parts)
    gross = q - cash if buy else cash
    return 100 * (gross - truncate(fee(q, cash))) / q


def sensitivity(paths, delay):
    changes = []
    for path in paths.values():
        sale, cover = exits.recheck(path, delay)
        if sale is None or cover is None:
            continue
        _, direct, hedge = path[0]
        t, bid, offer = path[delay]
        x = repriced(bid.basket(t + delay, False, direct.bid), False)
        y = repriced(offer.basket(t + delay, True, hedge.ask), True)
        changes.append((cover - sale, y - x))
    if not changes:
        raise ValueError("No paired routes")
    a, b = zip(*changes)
    return len(changes), mean(a), mean(b), max(abs(x - y) for x, y in changes)


def main():
    rows = load()
    print("Date        Incoming   Exact .04   Exact .05   By level   Testable   Mean closer")
    for d in DAYS:
        cols = ("records", "exact", "exact_05", "exact_levels", "disputed", "closer_mean")
        print(d, *(f"{sum(rows[d, 'incoming', b][k] for b in (0, 1)):>10,}" for k in cols))
    for role in ("incoming", "maker"):
        for flag in (0, 1):
            selected = [rows[d, role, flag] for d in DAYS]
            k = "above" if role == "incoming" else "positive"
            print(f"{role}, builder={flag}, {k}: {sum(r[k] for r in selected):,}"
                  f" / {sum(r['records'] for r in selected):,}")
    paths = exits.load()
    print("Cover minus sale (cents/share), fixed triggers and limits")
    for lag in exits.DELAYS:
        n, a, b, gap = sensitivity(paths, lag)
        print(f"{lag:4} ms  n={n}  original {a:.4f}  repriced {b:.4f}  max change {gap:.4f}")


if __name__ == "__main__":
    main()
