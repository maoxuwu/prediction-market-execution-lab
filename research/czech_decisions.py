"""Compare the same Czech forecasts under different costs of a false win call."""
import argparse
from dataclasses import dataclass
from fractions import Fraction as F

from .czech import HALF, Race, elections, forecast, history, load, mean, replay

THREE = F(3, 4)


@dataclass(frozen=True)
class Decision:
    n: int
    corrected: int
    spoiled: int
    lead: F
    historical: F
    best_constant: F


def constant(t, n, wins):
    return min(t * (n - wins), (1 - t) * wins) / n


def decisions(predictions, t):
    """Use p > t. Charge t for a false win and 1-t for a missed win."""
    if not isinstance(t, F) or not 0 < t < 1:
        raise ValueError("Use an exact threshold strictly between zero and one")
    result = {}
    for year, group in elections(predictions):
        valid = [p for p in group if p.won is not None]
        if not valid:
            raise ValueError("Need an observed outcome")
        q = h = F()
        corrected = spoiled = wins = 0
        for p in valid:
            cost = 1 - t if p.won else t
            misses_q = (p.q > t) != p.won
            misses_h = (p.h > t) != p.won
            corrected += misses_h and not misses_q
            spoiled += misses_q and not misses_h
            q += cost * misses_q
            h += cost * misses_h
            wins += p.won
        n = len(valid)
        result[year] = Decision(n, corrected, spoiled, q / n, h / n, constant(t, n, wins))
    return result


def groups(values):
    years = sorted(values)
    mid = len(years) // 2
    if not mid:
        raise ValueError("Need two elections")
    result = {"All": mean(values.values()), "Early": mean(values[y] for y in years[:mid]),
              "Late": mean(values[y] for y in years[mid:])}
    for year in years:
        result[f"Skip {year}"] = mean(values[y] for y in years if y != year)
    return result


def risk_limits(past, known, n, wins, t):
    """Bound q minus the better constant. The extra n rows include the specified number of winners."""
    if (not known or any(r.won is None for r in known)
            or type(n) is not int or type(wins) is not int or not 0 <= wins <= n
            or not isinstance(t, F) or not 0 < t < 1):
        raise ValueError("Invalid counts")
    low = high = F()
    for race in known:
        # A low forecast hurts a winner, a high forecast hurts a loser.
        lower = forecast(past, race.lead)
        upper = forecast(past, race.lead, fill=1)
        if race.won:
            low += (1 - t) * (upper < t)
            high += (1 - t) * (lower <= t)
        else:
            low += t * (lower > t)
            high += t * (upper >= t)
    # Extra rows may all be right or all wrong. Include them in both denominators.
    high += wins * (1 - t) + (n - wins) * t
    size = len(known) + n
    best = constant(t, size, wins + sum(r.won for r in known))
    return low / size - best, high / size - best


def bounds(rows, n, wins, t):
    """Allow zero or one new race in 1998 and n in 2006, with arbitrary shares."""
    past = []
    lower, upper = {}, {}
    for year, records in elections(rows):
        known = [r for r in records if r.note == "ordinary"]
        gaps = sum(r.note in {"partial", "disputed"} for r in records)
        if len(past) >= 4:
            if gaps != (3 if year == 2006 else 0) or type(n) is not int or not 0 <= n <= 3:
                raise ValueError("Unexpected gap pattern")
            extra = (n, wins) if year == 2006 else (0, 0)
            lower[year], upper[year] = risk_limits(past, known, *extra, t)
        # Retain all the possible gaps when bounding later forecasts.
        past.append(history(known, gaps))
    return groups(lower), groups(upper)


def example(rows):
    """A hypothetical replacement, keeping the original incomplete row excluded."""
    alternative = Race(2006, F(4, 5), F(9, 10))
    return [alternative if r.note == "disputed" else r for r in rows]


def compare(rows, t):
    panel = decisions(replay(rows), t)
    return groups({y: d.lead - d.best_constant for y, d in panel.items()})


def chart(predictions):
    """Show three comparisons on an identical scale."""
    from .czech_chart import INK, MUTED, PALE, RED, TEAL

    equal = decisions(predictions, HALF)
    triple = decisions(predictions, THREE)
    if len(equal) != 11:
        raise ValueError("This chart needs eleven election years")
    body = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1050" height="570" '
        'viewBox="0 0 1050 570" role="img" aria-labelledby="title desc">',
        '<title id="title">Cost of the lead model minus the comparison cost</title>',
        '<desc id="desc">Eleven Czech Senate elections. Bars to the left show savings. '
        'At three to one the lead model saves cost in every election against the '
        'historical rate, and in seven against the better constant call.</desc>',
        '<rect width="1050" height="570" fill="#fcfcfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, s, size=16, color=INK, anchor="start", weight=400):
        body.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                    f'text-anchor="{anchor}" font-weight="{weight}">{s}</text>')

    def line(x, y, x2, y2, color=PALE, width=1):
        body.append(f'<line x1="{x}" x2="{x2}" y1="{y}" y2="{y2}" '
                    f'stroke="{color}" stroke-width="{width}"/>')

    text(26, 38, "When did the lead model save cost?", 27, weight=700)
    text(26, 66, "Czech Senate runoffs   /   Change in cost per race   /   Negative values favour the lead model",
         17, MUTED)
    line(26, 84, 1024, 84)
    text(26, 142, "Year", 17, weight=700)
    axes = (238, 552, 866)
    for x, costs, baseline in zip(axes, ("Equal costs", "3 to 1", "3 to 1"),
                                  ("Historical rate", "Historical rate", "Best constant in hindsight"),
                                  strict=True):
        text(x, 113, costs, 19, INK, "middle", 700)
        text(x, 140, baseline, 16, MUTED, "middle")
        for k, label in [(-100, "−0.10"), (0, "0"), (100, "+0.10")]:
            line(x + k, 176, x + k, 514, MUTED if k == 0 else PALE)
            text(x + k, 167, label, 15, MUTED, "middle")

    for i, year in enumerate(sorted(equal)):
        y = 190 + i * 31
        text(26, y + 6, year, 17, weight=700)
        a, b = equal[year], triple[year]
        diffs = (a.lead - a.historical, b.lead - b.historical, b.lead - b.best_constant)
        for x, d in zip(axes, diffs, strict=True):
            if d:
                line(x, y, round(x + 1000 * float(d), 2), y, TEAL if d < 0 else RED, 14)
            else:
                body.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{MUTED}"/>')
    line(26, 525, 1024, 525)
    text(26, 551, "Source © Český statistický úřad 2026   ·   Adapted under CC BY 4.0", 15, MUTED)
    text(1024, 551, "Left saves cost   /   Dot ties   /   Right adds cost", 15, INK, "end", 700)
    return "\n".join(body + ["</g>", "</svg>"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the decision chart instead")
    args = parser.parse_args()
    rows = load()
    predictions = replay(rows)
    if args.svg:
        print(chart(predictions))
        return
    print("Cost  Corrected  Spoiled    q minus h    q minus best constant")
    for t in (F(1, 4), HALF, THREE):
        panel = decisions(predictions, t).values()
        delta = mean(d.lead - d.historical for d in panel)
        best = mean(d.lead - d.best_constant for d in panel)
        print(f"{str(t):>4}  {sum(d.corrected for d in panel):9d}  {sum(d.spoiled for d in panel):7d}"
              f"  {float(delta):+11.6f}  {float(best):+23.6f}")
    print("\nChange against the better constant at 3/4")
    print("Group         Original    Three reversals")
    alt = compare(example(rows), THREE)
    for name, loss in compare(rows, THREE).items():
        print(f"{name:<10}  {float(loss):+10.6f}  {float(alt[name]):+18.6f}")
    print("\nOuter bounds across 14 groups by number of disputed races and wins")
    print("Present  Wins   Lower at 1/2   Upper at 3/4")
    for n in range(4):
        for wins in range(n + 1):
            lo = min(bounds(rows, n, wins, HALF)[0].values())
            hi = max(bounds(rows, n, wins, THREE)[1].values())
            print(f"{n:7d}  {wins:4d}   {float(lo):+12.6f}   {float(hi):+12.6f}")


if __name__ == "__main__":
    main()
