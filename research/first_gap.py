"""First occurrence of an adoption gap under a half-count forecast."""

import argparse
from dataclasses import dataclass
from datetime import date
from fractions import Fraction as F


@dataclass(frozen=True)
class Day:
    day: date
    proposals: int
    visible: int
    gap_probability: F
    by_low: F
    by_high: F
    on_low: F
    on_high: F
    independent_by: F | None


def sample(cells):
    """Return zero-gap training dates, the test calendar and separate outcomes."""
    from research import nested

    daily = nested.totals(cells)
    days = sorted((day, sum(c), c[1]) for (day, form), c in daily.items()
                  if form == "initiative")
    training = [(d, k) for d, _, k in days if d.year < 2010]
    if not training or any(k for _, k in training):
        raise ValueError("Expected training dates with no gaps")
    calendar = [(d, m) for d, m, _ in days if d.year >= 2010]
    if not calendar:
        raise ValueError("Missing test dates")
    return [d for d, _ in training], calendar, [y for d, _, y in days if d.year >= 2010]


def forecast(training, calendar, lag=7):
    """Cumulative and pointwise bounds along the history with no earlier gaps.

    q is the conditional mean of the fraction with a gap on a date.
    Only dates strictly more than lag days old are visible. All training
    dates must have reported. A positive fraction is between 1/m and 1.
    """
    past = tuple(training)
    if type(lag) is not int or lag < 0:
        raise ValueError("Use a nonnegative integer lag")
    if (not past or any(type(d) is not date for d in past)
            or tuple(sorted(set(past))) != past):
        raise ValueError("Training dates must be distinct and chronological")
    seen = []
    fewest_zeros = [F(1)]
    most_zeros = [F(1)]
    independent = F(1)
    result = []
    for day, m in calendar:
        if type(m) is not int or m <= 0 or type(day) is not date:
            raise ValueError("Expected a date and a positive proposal count")
        if (day - past[-1]).days <= lag or (seen and day <= seen[-1]):
            raise ValueError("Check the training cutoff and chronological order")
        r = sum((day - d).days > lag for d in seen)
        q = F(1, 2 * (len(past) + r + 2))

        # Only the visible prefix is conditioned on. Earlier positive dates
        # with unreleased results can absorb some of today's required mass.
        low, high = fewest_zeros[-1], most_zeros[-1]
        on_low = max(F(0), low - (1 - q) * fewest_zeros[r])
        on_high = min(high, m * q * most_zeros[r])
        fewest_zeros.append(max(F(0), low - m * q * fewest_zeros[r]))
        most_zeros.append(min(high, (1 - q) * most_zeros[r]))
        if r == len(seen) and independent is not None:
            independent *= (1 - q)**m
        else:
            independent = None
        result.append(Day(day, m, r, q, 1 - most_zeros[-1], 1 - fewest_zeros[-1],
                          on_low, on_high, None if independent is None else 1 - independent))
        seen.append(day)
    if not result:
        raise ValueError("Empty calendar")
    return tuple(result)


def first(observed):
    """Find the first positive observation only after computing the curve."""
    for index, count in enumerate(observed):
        if type(count) is not int or count < 0:
            raise ValueError("Gap counts must be nonnegative integers")
        if count:
            return index
    return None


def pct(p):
    return f"{float(p):.3%}"


def summary(rows, observed):
    if (len(rows) != len(observed)
            or any(type(y) is not int or not 0 <= y <= row.proposals
                   for row, y in zip(rows, observed))):
        raise ValueError("Each date must have a valid observation")
    i = first(observed)
    if i is None:
        return f"No gaps across {len(rows)} voting dates."
    r = rows[i]
    lines = [
        f"First gap on {r.day}, voting date {i + 1} of {len(rows)}",
        f"Proposals with a gap on that date   {observed[i]} of {r.proposals}",
        f"Per proposal, given no prior gap    {r.gap_probability}",
        f"First gap by that date              {pct(r.by_low)} to {pct(r.by_high)}",
        f"First gap on that date              {pct(r.on_low)} to {pct(r.on_high)}",
    ]
    if r.independent_by is not None:
        lines.append(f"By then, conditional independence   {pct(r.independent_by)}")
    return "\n".join(lines)


def main():
    from research import swiss

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lag", type=int, choices=(7, 90), default=7)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--curve", action="store_true", help="Print the full calendar as CSV")
    mode.add_argument("--svg", action="store_true", help="Print the figure as SVG")
    args = parser.parse_args()
    training, dates, outcomes = sample(swiss.load())
    rows = forecast(training, dates, args.lag)
    if args.curve:
        print("date,proposals,visible,gap_if_none_earlier,by_low,by_high,on_low,on_high")
        for r in rows:
            numbers = (r.gap_probability, r.by_low, r.by_high, r.on_low, r.on_high)
            print(",".join([str(r.day), str(r.proposals), str(r.visible),
                            *(f"{float(v):.10f}" for v in numbers)]))
    elif args.svg:
        from research.first_gap_chart import draw
        print(draw(rows, first(outcomes), args.lag), end="")
    else:
        print(summary(rows, outcomes))


if __name__ == "__main__":
    main()
