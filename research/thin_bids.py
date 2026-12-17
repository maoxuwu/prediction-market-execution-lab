"""How often does a thin bid trade, and how often does the same match reach a lower price?"""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

DATA = Path(__file__).with_name("data") / "thin_bids.csv"
SIDES = ("thin", "thick")
FIELDS = ["contracts", "paired", "tied", "both"]
FIELDS += [f"{s}_{k}" for s in SIDES for k in ("at", "lower", "dual_lower", "below_only", "known", "down")]
for group in ("with", "without"):
    FIELDS += [f"{group}_{k}{t}" for t in (1, 5, 15) for k in ("seen", "down")]
    FIELDS += [f"{group}_{k}" for k in ("stayed", "recovered", "new")]


def valid(r):
    n = r["paired"] - r["tied"]
    if min(r.values()) < 0 or n < 0 or r["paired"] > 54*r["contracts"]:
        return False
    for side in SIDES:
        at, lower, dual, below, known, down = (r[f"{side}_{k}"] for k in
                                               ("at", "lower", "dual_lower", "below_only", "known", "down"))
        if not (dual <= r["both"] <= at <= n-below and dual <= lower <= at and down <= known <= at):
            return False
        if lower-dual > at-r["both"]:
            return False
    touches = r["thin_at"] + r["thick_at"]
    swept = r["thin_lower"] + r["thick_lower"]
    if touches-r["both"] > n:
        return False
    for label, count in (("with", swept), ("without", touches-swept)):
        a, b, both = (r[f"{label}_seen{i}"] for i in (1, 5, 15))
        stay, back, new = (r[f"{label}_{k}"] for k in ("stayed", "recovered", "new"))
        if stay+back+new > both or not new <= r[f"{label}_down15"] <= both-back:
            return False
        if not 0 <= r[f"{label}_down1"] - stay - back <= a-both:
            return False
        if not 0 <= r[f"{label}_down5"] - stay - new <= b-both:
            return False
        if both > min(a, b) or a+b-both > count:
            return False
        if any(r[f"{label}_down{i}"] > r[f"{label}_seen{i}"] for i in (1, 5, 15)):
            return False
    return (r["thin_known"] + r["thick_known"] == r["with_seen5"] + r["without_seen5"]
            and r["thin_down"] + r["thick_down"] == r["with_down5"] + r["without_down5"])


def read(path=DATA):
    out = {}
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["day", "race", *FIELDS]:
            raise ValueError("Unexpected columns")
        for row in reader:
            key = row.pop("day"), int(row.pop("race"))
            counts = Counter({k: int(v) for k, v in row.items()})
            if key in out or not valid(counts):
                raise ValueError(f"Inconsistent race counts at {key}")
            out[key] = counts
    return out


def pooled(rows):
    result = Counter()
    for row in rows:
        result.update(row)
    return result


def gaps(groups):
    """Every comparable group gets weight one. Keep null rates out of the comparison."""
    return [r["thin_lower"]/r["thin_at"] - r["thick_lower"]/r["thick_at"]
            for r in groups if r["thin_at"] and r["thick_at"]]


def rate(k, n):
    return f"{k}/{n} ({k/n:.2%})" if n else "unobserved"


def report(data):
    r = pooled(data.values())
    n = r["paired"] - r["tied"]
    print(f"{len(data)} races, {r['contracts']*54:,} scheduled, {r['paired']:,} paired, {r['tied']} tied")
    print("Side    At bid (E)          Lower in first group | E      Both conditions per quote")
    for s in SIDES:
        a, c = r[s+"_at"], r[s+"_lower"]
        print(f"{s:<8}{rate(a,n):<20}{rate(c,a):<30}{rate(c,n)}")
    print("Same time with E on both sides:", *(rate(r[s+"_dual_lower"], r["both"]) for s in SIDES))
    print("At least one share below with E absent:", *(r[s+"_below_only"] for s in SIDES))
    days = defaultdict(Counter)
    for (day, _), row in data.items():
        days[day].update(row)
    for unit, groups in (("date", days), ("race", data)):
        d = gaps(groups.values())
        if d:
            print(f"Equal {unit} conditional gap: {100*fmean(d):+.2f} pp across {len(d)} comparable groups")
    print("Within E                  Bid lower at 1m     Bid lower at 5m     Bid at 5m below 1m")
    for prefix in ("with", "without"):
        v = [rate(r[f"{prefix}_down{t}"], r[f"{prefix}_seen{t}"]) for t in (1, 5, 15)]
        print(f"{prefix + ' lower leg':<26}{v[0]:<20}{v[1]:<20}{v[2]}")
    for prefix in ("with", "without"):
        stay, back = r[prefix+"_stayed"], r[prefix+"_recovered"]
        print(f"{prefix} lower leg, still below initial bid among early declines: {rate(stay, stay+back)}")
    for s in SIDES:
        a, k, d = r[s+"_at"], r[s+"_known"], r[s+"_down"]
        if a:
            print(f"{s} 5m downside among E including missing: [{d/a:.2%}, {(d+a-k)/a:.2%}]")


def main():
    data = read()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--omit", choices=sorted({d for d, _ in data}), help="Exclude one election date")
    omit = parser.parse_args().omit
    report({k: v for k, v in data.items() if k[0] != omit})


if __name__ == "__main__":
    main()
