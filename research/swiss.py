"""Does a finer breakdown of parliamentary votes improve a forecast?"""

import argparse
import csv
import hashlib
import io
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction as F
from pathlib import Path

from research.rebuild_swiss import FORMS, HEADER

PANEL = Path(__file__).with_name("data") / "swiss.csv"
CHECKSUM = "0f11f59245e9c18a889553dddf32aba13845f134eb7d08267a9c1fe62e77f734"
MODELS = ("form", "advice", "repeat", "matched", "band")


@dataclass(frozen=True)
class Cell:
    day: date
    form: str
    advice: str
    support: str
    proposals: int
    adopted: int
    popular_only: int


def load(path=PANEL):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != CHECKSUM:
        raise ValueError("Unexpected Swissvotes panel")
    rows = csv.reader(io.StringIO(data.decode("utf-8")))
    if next(rows) != HEADER:
        raise ValueError("Unexpected columns")
    cells = []
    for day, form, advice, support, n, passed, extra in rows:
        c = Cell(date.fromisoformat(day), form, advice, support, int(n), int(passed), int(extra))
        if form not in FORMS.values() or not (0 <= c.adopted <= c.adopted + c.popular_only <= c.proposals):
            raise ValueError("Invalid group")
        cells.append(c)
    return cells


def counts(history, level, by_day):
    """Pool all matching proposals *within* each date before giving it one vote."""
    buckets = defaultdict(lambda: [0, 0])
    for c in history:
        key = (c.form, c.advice, c.support)[:level]
        buckets[c.day, key][0] += c.adopted
        buckets[c.day, key][1] += c.proposals
    totals = defaultdict(lambda: [F(0), 0])
    for (_, key), (yes, n) in buckets.items():
        totals[key][0] += F(yes, n) if by_day else yes
        totals[key][1] += 1 if by_day else n
    return dict(totals)


def forecast(group, prior, weight=8):
    """The forecast uses only the group key and aggregates of earlier days."""
    form, advice, band = prior
    hits, days = form.get(group[:1], (F(0), 0))
    base = (1 + hits) / (2 + days)
    if group[1] == "none":
        return dict.fromkeys(MODELS, base)
    total, n = advice.get(group[:2], (F(0), 0))
    wins, k = band.get(group, (F(0), 0))
    direction = (weight * base + total) / (weight + n)
    # One control repeats the parent update. The other keeps the child's weight.
    repeat = (weight * direction + total) / (weight + n)
    matched = (weight * direction + k * total / n) / (weight + k) if n else direction
    refined = (weight * direction + wins) / (weight + k)
    return dict(zip(MODELS, (base, direction, repeat, matched, refined)))


def brier_sum(probability, cases, wins):
    """Sum individual squared errors without scoring against a group mean."""
    return wins * (1 - probability) ** 2 + (cases - wins) * probability ** 2


def replay(cells, *, weight=8, lag=7, by_day=True, popular=False, advised_only=False):
    if weight <= 0 or lag < 0:
        raise ValueError("Invalid shrinkage or label lag")
    days = defaultdict(list)
    for cell in cells:
        days[cell.day].append(cell)
    results = {}
    for day in sorted(days):
        if day.year < 2010:
            continue
        history = [c for c in cells if c.day < day - timedelta(days=lag)]
        prior = [counts(history, level, by_day) for level in (1, 2, 3)]
        sums = dict.fromkeys(MODELS, F(0))
        size = 0
        for c in days[day]:
            # Restrict scoring only. Unavailable advice still belongs in form history.
            if advised_only and c.advice == "none":
                continue
            prices = forecast((c.form, c.advice, c.support), prior, weight)
            size += c.proposals
            wins = c.adopted + (c.popular_only if popular else 0)
            for model, p in prices.items():
                sums[model] += brier_sum(p, c.proposals, wins)
        if size:
            results[day] = {name: loss / size for name, loss in sums.items()}
    return results


def mean(scores, name):
    return sum(row[name] for row in scores.values()) / len(scores)


def difference(scores):
    return mean(scores, "band") - mean(scores, "advice")


def omit(scores, years=False):
    """Reweight completed test scores only. Each training set stays intact."""
    key = (lambda d: d.year) if years else (lambda d: d)
    return {drop: difference({d: r for d, r in scores.items() if key(d) != drop})
            for drop in sorted(set(map(key, scores)))}


def report(cells, daily=False):
    scores = replay(cells)
    print("Swiss federal votes  |  Brier loss per voting day  |  lower is better")
    print(f"{'Period':12}{'Days':>5}{'Form':>12}{'Advice':>12}{'Band':>12}{'Band - advice':>17}")
    for start, end in ((2010, 2017), (2018, 2025), (2010, 2025)):
        part = {d: row for d, row in scores.items() if start <= d.year <= end}
        losses = "".join(f"{float(mean(part, m)):12.6f}" for m in ("form", "advice", "band"))
        print(f"{start}-{end}   {len(part):5}{losses}{float(difference(part)):+17.6f}")
    for name in ("repeat", "matched"):
        value = mean(scores, "band") - mean(scores, name)
        print(f"Band minus {name:7} {float(value):+.6f}")
    print(f"Change only test labels to popular majority {float(difference(replay(cells, popular=True))):+.6f}")
    advised = replay(cells, advised_only=True)
    print(f"Score only proposals with advice {float(difference(advised)):+.6f}")
    drops = omit(scores)
    reversals = [d for d in drops if drops[d] > 0]
    print(f"Removing one day reverses the sign in {len(reversals)} of {len(scores)} cases.")
    for day in (max(drops, key=drops.get), min(drops, key=drops.get)):
        print(f"Without {day}  {float(drops[day]):+.6f}")
    if daily:
        print("Day           Band - advice   Mean without day")
        for day, row in scores.items():
            print(f"{day} {float(row['band'] - row['advice']):+16.9f} {float(drops[day]):+18.9f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily", action="store_true", help="Show the single-day deletion checks")
    report(load(), parser.parse_args().daily)
