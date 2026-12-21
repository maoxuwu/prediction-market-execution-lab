"""Two ways to restrict decision costs, illustrated on a fixed runoff archive."""
from argparse import ArgumentParser
from dataclasses import dataclass
from fractions import Fraction as F

from research.czech import elections, load, replay


HALF = F(1, 2)
BUDGET = F(1, 200)

# A hand-chosen continuous comparison function, used unchanged in all periods.
GUIDE = tuple((F(x, 100), F(y, 200)) for x, y in
              ((0, 0), (40, 0), (45, 5), (55, 5), (73, -13), (86, 0), (100, 0)))


@dataclass(frozen=True)
class Line:
    start: F
    end: F
    slope: F
    intercept: F

    def __call__(self, t):
        return self.intercept + self.slope * t


@dataclass(frozen=True)
class Comparison:
    uniform: F
    band_example: F
    distance_example: F
    shifted_example: F
    residual: F
    joint_upper: F


def periods(predictions):
    """Give equal weight to years. Omit only records without a binary label."""
    groups = [tuple(p for p in day if p.won is not None)
              for _, day in elections(predictions)]
    if len(groups) < 2 or not all(groups):
        raise ValueError("Each period needs an election and each election a known outcome")
    mid = len(groups) // 2
    return {"All": groups, "Early": groups[:mid], "Late": groups[mid:]}


def curve(groups):
    """Loss of q minus loss of h, at each threshold t. The left endpoint belongs."""
    if not groups or not all(groups):
        raise ValueError("Empty sample or election")
    events = {F(0): (F(), F()), F(1): (F(), F())}
    for day in groups:
        weight = F(1, len(groups) * len(day))
        for row in day:
            if row.won not in (0, 1) or any(not isinstance(v, F) or not 0 <= v <= 1
                                             for v in (row.q, row.h)):
                raise ValueError("Need exact probabilities and binary labels")
            # q's win call vanishes at q, h's at h. The two initial terms cancel.
            for t, jump in ((row.q, -weight), (row.h, weight)):
                slope, base = events.get(t, (F(), F()))
                events[t] = slope + jump, base - jump * row.won
    lines = []
    last = slope = base = F()
    for t, (ds, db) in sorted(events.items()):
        if last < t:
            lines.append(Line(last, t, slope, base))
        last = t
        slope += ds
        base += db
    return lines


def integral(lines, left=F(0), right=F(1)):
    """Exact trapezoids within each open piece, including any endpoint limits."""
    if not 0 <= left <= right <= 1:
        raise ValueError("Invalid integration interval")
    result = F()
    for segment in lines:
        a, b = max(left, segment.start), min(right, segment.end)
        if a < b:
            result += (b - a) * segment((a + b) / 2)
    return result


def absolute_area(a, b, x, y):
    """Length [a,b] times the mean absolute height of a linear segment."""
    if x * y >= 0:
        return (b - a) * (abs(x) + abs(y)) / 2
    # Split into triangles at zero.
    return (b - a) * (x * x + y * y) / (2 * (abs(x) + abs(y)))


def residual(lines, guide=GUIDE):
    """Integral of the absolute deviation from a continuous half-Lipschitz guide."""
    if len(guide) < 2 or guide[0][0] != 0 or guide[-1][0] != 1:
        raise ValueError("The guide must cover the whole interval")
    area = F()
    for (l, u), (r, v) in zip(guide, guide[1:]):
        if r <= l or 2 * abs(v - u) > r - l:
            raise ValueError("The guide needs increasing costs and slopes at most 1/2 in magnitude")
        slope = (v - u) / (r - l)
        for segment in lines:
            a, b = max(l, segment.start), min(r, segment.end)
            if a < b:
                x = segment(a) - u - (a - l) * slope
                y = segment(b) - u - (b - l) * slope
                area += absolute_area(a, b, x, y)
    return area


def concentrate(lines, start):
    """Move 0.099 of the original uniform mass into the 0.001 immediately to its left."""
    width = F(1, 1000)
    return (integral(lines) - integral(lines, start, start + 99 * width)
            + 99 * integral(lines, start - width, start))


def compare(lines):
    base = integral(lines)
    wide = (base + HALF * integral(lines, F(35, 100), F(60, 100))
            - HALF * integral(lines, F(60, 100), F(85, 100)))
    area = residual(lines)
    return Comparison(base, wide, concentrate(lines, F(599, 1000)),
                      concentrate(lines, F(600, 1000)), area, base + HALF * (area + BUDGET))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="show the early period as SVG")
    args = parser.parse_args()
    samples = periods(replay(load()))
    if args.svg:
        from research.cost_shift_chart import chart
        print(chart(curve(samples["Early"])))
        return
    print("Mean cost of the lead forecast minus the historical rate")
    print("Period      Uniform    Band only    Move only      Shifted     Residual    Joint cap")
    for name, groups in samples.items():
        c = compare(curve(groups))
        values = (c.uniform, c.band_example, c.distance_example, c.shifted_example,
                  c.residual, c.joint_upper)
        print(f"{name:6}" + "".join(f"{float(v):13.8f}" for v in values))


if __name__ == "__main__":
    main()
