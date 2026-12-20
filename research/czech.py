"""How can the first-round lead improve Brier loss but miss every election mean?"""

import argparse
import csv
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
from itertools import groupby
from pathlib import Path

DATA = Path(__file__).parent / "data" / "czech.csv"
DIGEST = "13db1e50c2a572912e150fd2a16897c024ab26a4d50776f27f44a59e3dd8a730"
HALF = F(1, 2)
YEARS = tuple(range(1996, 2025, 2))
SIZES = (77, 27, 26, 26, 26, 27, 26, 27, 27, 27, 27, 25, 26, 24, 22)


def mean(values):
    values = list(values)
    return sum(values, F()) / len(values)


@dataclass(frozen=True)
class Race:
    year: int
    lead: F
    threshold: F | None
    note: str = "ordinary"

    def __post_init__(self):
        if self.note not in {"ordinary", "partial", "void", "disputed"}:
            raise ValueError("Unknown source status")
        if not HALF < self.lead < 1:
            raise ValueError("A unique first-round leader is required")
        if (self.threshold is None) != (self.note == "void"):
            raise ValueError("Omit the outcome of a void race")
        if self.threshold is not None:
            second = HALF + self.lead - self.threshold
            if second == HALF or not 0 <= second <= 1:
                raise ValueError("Invalid or tied runoff")

    @property
    def won(self):
        if self.threshold is None:
            return None
        return int(self.lead > self.threshold)


@dataclass(frozen=True)
class History:
    cuts: tuple[F, ...]
    wins: int
    gaps: int = 0

    def __post_init__(self):
        if not self.cuts or tuple(sorted(self.cuts)) != self.cuts:
            raise ValueError("Need a nonempty sorted record for each earlier election")
        if not 0 <= self.wins <= len(self.cuts) or self.gaps < 0:
            raise ValueError("Invalid historical counts")

    def count(self, lead):
        if lead is None:
            return self.wins
        # One hit above a threshold and half a hit at equality.
        return F(bisect_left(self.cuts, lead) + bisect_right(self.cuts, lead), 2)


@dataclass(frozen=True)
class Prediction:
    year: int
    lead: F
    q: F
    h: F
    won: int | None


@dataclass(frozen=True)
class Score:
    year: int
    n: int
    rate: F
    q_mean: F
    h: F
    loss_q: F
    loss_h: F
    level: F
    within: F

    @property
    def change(self):
        return self.loss_q - self.loss_h


def load(path=DATA):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("The runoff table changed")
    table = csv.DictReader(raw.decode("ascii").splitlines())
    if table.fieldnames != ["year", "lead", "threshold", "note"]:
        raise ValueError("Unexpected columns")
    rows = [Race(int(r["year"]), F(r["lead"]),
                 F(r["threshold"]) if r["threshold"] else None, r["note"]) for r in table]
    if Counter(r.year for r in rows) != dict(zip(YEARS, SIZES, strict=True)):
        raise ValueError("Unexpected coverage")
    special = Counter((r.year, r.note) for r in rows if r.note != "ordinary")
    if special != {(1998, "partial"): 1, (2006, "disputed"): 3, (2016, "void"): 1}:
        raise ValueError("Unexpected exclusions")
    return rows


def elections(rows):
    for year, group in groupby(sorted(rows, key=lambda r: r.year), key=lambda r: r.year):
        yield year, list(group)


def history(races, gaps=0):
    valid = [r for r in races if r.won is not None]
    return History(tuple(sorted(r.threshold for r in valid)), sum(r.won for r in valid), gaps)


def forecast(past, lead=None, *, fill=0):
    """A missing lead requests the historical win rate. Fill is for bounds only."""
    if len(past) < 4 or fill not in (0, 1):
        raise ValueError("Need four earlier elections and a binary fill")
    total = sum(F(y.count(lead) + fill * y.gaps, len(y.cuts) + y.gaps) for y in past)
    return (1 + total) / (len(past) + 2)


def replay(rows, *, include_partial=False, drop_disputed=False, omit=None):
    past = []
    predictions = []
    for year, group in elections(rows):
        if year == omit:
            continue
        batch = [r for r in group if (include_partial or r.note != "partial")
                 and not (drop_disputed and r.note == "disputed")]
        if len(past) >= 4:
            h = forecast(past)
            estimates = [forecast(past, r.lead) for r in batch]
            predictions.extend(Prediction(year, r.lead, q, h, r.won)
                               for r, q in zip(batch, estimates, strict=True))
        past.append(history(batch))
    return predictions


def annual(predictions):
    scores = []
    for year, batch in elections(predictions):
        rows = [p for p in batch if p.won is not None]
        if not rows or len({p.h for p in rows}) != 1:
            raise ValueError("Each scored election needs outcomes and one baseline")
        h = rows[0].h
        m = mean(p.q for p in rows)
        w = mean(p.won for p in rows)
        loss_q = mean((p.q - p.won) ** 2 for p in rows)
        loss_h = mean((h - p.won) ** 2 for p in rows)
        level = (m - w) ** 2 - (h - w) ** 2
        variance = mean((p.q - m) ** 2 for p in rows)
        covariance = mean((p.q - m) * (p.won - w) for p in rows)
        within = variance - 2 * covariance
        if level + within != loss_q - loss_h:
            raise ArithmeticError("Brier decomposition failed")
        scores.append(Score(year, len(rows), w, m, h, loss_q, loss_h, level, within))
    return scores


def upper_change(past, known, gaps):
    """An upper bound. Give each q its own hostile history and h its best common value."""
    lo, hi = forecast(past, fill=0), forecast(past, fill=1)

    def worst(lead, won):
        q = forecast(past, lead, fill=1 - won)
        return (q - won) ** 2

    fixed = sum(worst(r.lead, r.won) for r in known)
    wins = sum(r.won for r in known)
    # Any extra winner has lead > 1/2 and any extra loser has lead < 1.
    yes, no = worst(HALF, 1), worst(F(1), 0)
    bounds = []
    for n in range(gaps + 1):
        for w in range(n + 1):
            size = len(known) + n
            rate = F(wins + w, size)
            best_h = min(hi, max(lo, rate))
            lower_loss_h = rate * (1 - rate) + (best_h - rate) ** 2
            bounds.append((fixed + w * yes + (n - w) * no) / size - lower_loss_h)
    return max(bounds)


def stress(rows):
    past = []
    bounds = []
    for year, group in elections(rows):
        known = [r for r in group if r.note == "ordinary"]
        gaps = sum(r.note in {"partial", "disputed"} for r in group)
        if len(past) >= 4:
            bounds.append(upper_change(past, known, gaps))
        past.append(history(known, gaps))
    return bounds


def show(rows, scores):
    print("Year   n   Mean q        h    Win rate    Brier q    Brier h     Change")
    for r in scores:
        print(f"{r.year}  {r.n:2}  {float(r.q_mean):7.2%}  {float(r.h):7.2%}"
              f"  {float(r.rate):9.2%}  {float(r.loss_q):9.6f}  {float(r.loss_h):9.6f}"
              f"  {float(r.change):+9.6f}")
    print(f"\n{len(scores)} elections, {sum(r.n for r in scores)} scored runoffs")
    print("Below the observed rate", sum(r.q_mean < r.rate for r in scores))
    print("Lower Brier loss", sum(r.change < 0 for r in scores))
    print("Equal election weights")
    for key in ("q_mean", "h", "rate", "loss_q", "loss_h", "level", "within", "change"):
        print(f"  {key:<15} {float(mean(getattr(r, key) for r in scores)):.9f}")

    def change(**options):
        return mean(r.change for r in annual(replay(rows, **options)))

    print(f"Use incomplete totals    {float(change(include_partial=True)):+.9f}")
    print(f"Remove three disputes    {float(change(drop_disputed=True)):+.9f}")
    print(f"Omit the 2006 election   {float(change(omit=2006)):+.9f}")
    refits = [change(omit=y) for y in YEARS]
    print(f"Omit one and refit       {float(min(refits)):+.9f} to {float(max(refits)):+.9f}")
    bounds = stress(rows)
    print("Upper bounds with four records left open")
    for label, values in (("All", bounds), ("2004–12", bounds[:5]), ("2014–24", bounds[5:])):
        print(f"  {label:<15} {float(mean(values)):+.9f}")
    print(f"  Drop one score  {float(max(mean(bounds[:i] + bounds[i+1:]) for i in range(len(bounds)))):+.9f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the chart as SVG instead")
    args = parser.parse_args()
    rows = load()
    scores = annual(replay(rows))
    if args.svg:
        from .czech_chart import chart
        print(chart(scores))
    else:
        show(rows, scores)


if __name__ == "__main__":
    main()
