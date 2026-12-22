"""When two smoothed event probabilities leave a possible outcome at zero."""

from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction as F
from math import fsum, inf, log

from research import swiss

FORMS = ("mandatory", "initiative", "optional")
MODELS = ("binary", "split", "keep_popular", "keep_legal")
EVENTS = ("legal", "popular", "gap")


@dataclass(frozen=True)
class Report:
    day: date
    form: str
    counts: tuple
    prior_days: int
    predictions: tuple

    def probabilities(self, model):
        """Convert three disjoint probabilities to three event forecasts."""
        passed, gap, rejected = self.predictions[MODELS.index(model)]
        return passed, 1 - rejected, gap


def smooth(history, form, model):
    """Each entry is a three-way total for one voting date and legal form."""
    if form not in FORMS or model not in MODELS:
        raise ValueError("Unknown legal form or model")
    increments = {
        "binary": (4, 0, 4),
        "split": (3, 2, 3),
        "keep_popular": (2, 2, 4),
        "keep_legal": (4, 2, 2),
    }
    extra = increments["binary" if form == "optional" else model]
    mass = [F(v, 4) for v in extra]
    n = 0
    for counts in history:
        if (len(counts) != 3 or any(type(v) is not int or v < 0 for v in counts)
                or not sum(counts) or (form == "optional" and counts[1])):
            raise ValueError("Invalid vote counts")
        for i, count in enumerate(counts):
            mass[i] += F(count, sum(counts))
        n += 1
    return tuple(x / (n + 2) for x in mass)


def totals(cells):
    """Pool advice and support subgroups before calculating a daily fraction."""
    table = defaultdict(lambda: [0, 0, 0])
    for c in cells:
        if not 1980 <= c.day.year <= 2025 or c.form not in FORMS:
            raise ValueError("Outside the panel")
        no = c.proposals - c.adopted - c.popular_only
        if (c.proposals <= 0 or min(no, c.adopted, c.popular_only) < 0
                or (c.form == "optional" and c.popular_only)):
            raise ValueError("Invalid outcome counts")
        row = table[c.day, c.form]
        for i, v in enumerate((c.adopted, c.popular_only, no)):
            row[i] += v
    return {k: tuple(v) for k, v in table.items()}


def replay(cells, *, omit=None, lag=7):
    """Remove a date from both training and scoring. Never update within a day."""
    if type(lag) is not int or lag < 0:
        raise ValueError("Expected a nonnegative lag in days")
    table = totals(cells)
    if omit is not None and not any(d == omit and d.year >= 2010 for d, _ in table):
        raise ValueError("Unknown test date")
    reports = []
    for day, form in sorted(table):
        if day.year < 2010 or day == omit:
            continue
        cutoff = day - timedelta(days=lag)
        history = [counts for (d, k), counts in table.items()
                   if k == form and d < cutoff and d != omit]
        forecasts = tuple(smooth(history, form, model) for model in MODELS)
        reports.append(Report(day, form, table[day, form], len(history), forecasts))
    if not reports:
        raise ValueError("No test days")
    return reports


def log_term(count, q):
    if not count:
        return 0.0
    return -count * log(q) if q else inf


def losses(reports, model, event):
    """Equal weight per day, equal weight per proposal within a day."""
    j = EVENTS.index(event)
    daily = defaultdict(list)
    for r in reports:
        legal, gap, no = r.counts
        n = legal + gap + no
        wins = (legal, legal + gap, gap)[j]
        p = r.probabilities(model)[j]
        brier = wins * (1 - p)**2 + (n - wins) * p**2
        loss = log_term(wins, p) + log_term(n - wins, 1 - p)
        daily[r.day].append((n, brier, loss))
    if not daily:
        raise ValueError("No reports")
    def mean(k, add):
        return add(add(row[k] for row in rows) / sum(row[0] for row in rows)
                   for rows in daily.values()) / len(daily)
    return mean(1, sum), mean(2, fsum)


def counts(reports):
    exposed = [r for r in reports if r.form != "optional"]
    zeros = [r for r in exposed if not r.probabilities("binary")[2]]
    return (len({r.day for r in reports}), sum(sum(r.counts) for r in reports),
            sum(sum(r.counts) for r in exposed), sum(sum(r.counts) for r in zeros),
            sum(r.counts[1] for r in exposed), sum(r.counts[1] for r in zeros))


def summary(reports):
    head = "days,proposals,eligible,unseen,occurred,missed"
    lines = [head, ",".join(map(str, counts(reports))), "", "model,event,brier,log_loss"]
    for model in MODELS:
        for event in EVENTS:
            brier, loss = losses(reports, model, event)
            lines.append(f"{model},{event},{float(brier):.9f},{loss:.9f}")
    return "\n".join(lines)


def influence(cells):
    """Compare removing a score with deleting its feedback as well."""
    reports = replay(cells)
    for drop in sorted({r.day for r in reports}):
        fixed = [r for r in reports if r.day != drop]
        refit = replay(cells, omit=drop)
        for design, rows in (("score", fixed), ("refit", refit)):
            a, b = losses(rows, "binary", "gap")
            x, y = losses(rows, "split", "gap")
            yield drop, design, a, x, b, y


def main():
    parser = ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--omit", action="store_true", help="Drop each test day in turn")
    flags.add_argument("--svg", action="store_true", help="Print the chart as SVG")
    args = parser.parse_args()
    cells = swiss.load()
    if args.omit:
        print("date,design,binary_brier,split_brier,binary_log,split_log")
        for day, method, b, x, z, y in influence(cells):
            print(f"{day},{method},{float(b):.9f},{float(x):.9f},{z:.9f},{y:.9f}")
    elif args.svg:
        from research.nested_chart import draw
        print(draw(replay(cells)))
    else:
        print(summary(replay(cells)))


if __name__ == "__main__":
    main()
