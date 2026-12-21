"""One publication date per report in the UK by-election comparison."""

import argparse
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from itertools import groupby
from math import prod

from research import retention


# Floor each daily coefficient once. The average of L + w Q loses less
# than two units at this scale for every w in [0,1], on every path.
SCALE = 10**24
GAP = timedelta(days=14)


@dataclass(frozen=True)
class Day:
    poll: date
    term: int
    margins: tuple
    labels: tuple


@dataclass(frozen=True)
class State:
    visible: int
    minimum_delay: int
    linear: int
    quadratic: int


@dataclass(frozen=True)
class Result:
    count: int
    low: Fraction
    high: Fraction
    loose: Fraction
    best: tuple
    worst: tuple
    daily: tuple


def panel():
    """Read the same checked input, restoring its 15 decimal places."""
    rows = sorted(retention.load(), key=lambda r: r.day)
    result = []
    for poll, group in groupby(rows, key=lambda r: r.day):
        batch = tuple(group)
        if len({s.parliament for s in batch}) != 1:
            raise ValueError("A poll cannot span parliaments")
        result.append(Day(poll, batch[0].parliament,
                          tuple(Fraction(format(s.margin, ".15f")) for s in batch),
                          tuple(s.held for s in batch)))
    return tuple(result)


def available(dates, cutoff, delay):
    """Masks and the smallest delay cap supporting each one at this cutoff."""
    if type(delay) is not int or not 0 <= delay <= 365:
        raise ValueError("Delay must be an integer from 0 through 365")
    fixed = 0
    free = []
    for i, poll in enumerate(dates):
        age = (cutoff - poll).days
        if age > delay:
            fixed |= 1 << i
        elif age > 0:
            free.append((1 << i, age))
    if len(free) > 12:
        raise ValueError("Too many reports with uncertain timing for this replay")
    for choice in range(1 << len(free)):
        mask, required = fixed, 0
        for j, (bit, age) in enumerate(free):
            if choice & (1 << j):
                mask |= bit
            else:
                # Holding a report until the cutoff keeps it out of this decision.
                required = max(required, age)
        yield mask, required


def fit(history, margins):
    """Equal date weights. Accept target margins without the target labels."""
    n = len(history)
    if n < 8:
        raise ValueError("Need at least eight prior reports in every scenario")
    held = sum(Fraction(sum(g.labels), len(g.labels)) for g in history)
    base = (1 + held) / (2 + n)
    result = []
    for x in margins:
        weights = [(1 / (len(g.margins) * (1 + 100 * (m - x)**2)), y)
                   for g in history for m, y in zip(g.margins, g.labels, strict=True)]
        rate = sum(w * y for w, y in weights) / sum(w for w, y in weights)
        result.append((base, (1 + n * rate) / (2 + n)))
    return tuple(result)


def day_loss(forecasts, labels):
    """Extra loss at weight w is w times the line L + w Q."""
    linear = quadratic = Fraction()
    for (b, p), y in zip(forecasts, labels, strict=True):
        linear += 2 * (b - y) * (p - b)
        quadratic += (p - b)**2
    return linear * SCALE // len(labels), quadratic * SCALE // len(labels)


def prepare(days):
    dates = tuple(g.poll for g in days)
    layers = []
    for target in days:
        if target.term == 55:
            continue
        layer = []
        for mask, required in available(dates, target.poll - GAP, 365):
            history = [g for i, g in enumerate(days) if mask & (1 << i)]
            forecasts = fit(history, target.margins)
            layer.append(State(mask, required, *day_loss(forecasts, target.labels)))
        layers.append((target, tuple(layer)))
    return tuple(layers)


def solve(layers, delay, weight=Fraction(1)):
    """Sharp bounds for L + w Q at the displayed precision. At w=0 this is L."""
    if type(delay) is not int or not 0 <= delay <= 365:
        raise ValueError("Delay must be an integer from 0 through 365")
    if type(weight) not in (int, Fraction) or not 0 <= weight <= 1:
        raise ValueError("Use a rational weight between zero and one")
    if not layers or any(a.poll >= b.poll for (a, _), (b, _) in zip(layers, layers[1:])):
        raise ValueError("Need strictly increasing target dates")
    # Keep the minimum and its path, the maximum and the number of paths
    # ending with each set of visible reports.
    prev = {0: (0, (), 0, (), 1)}
    daily = []
    for _, layer in layers:
        curr = {}
        local = []
        for state in layer:
            if state.minimum_delay > delay:
                continue
            mask = state.visible
            value = weight.denominator * state.linear + weight.numerator * state.quadratic
            local.append((value, mask))
            past = [v for k, v in prev.items() if k & mask == k]
            if past:
                lo, best, *_ = min(past)
                hi, worst = max((v[2], v[3]) for v in past)
                curr[mask] = (lo + value, best + (mask,), hi + value,
                              worst + (mask,), sum(v[4] for v in past))
        if not curr:
            raise ValueError("No consistent path")
        prev = curr
        daily.append(min(local))
    divisor = weight.denominator * SCALE * len(layers)
    lo, best, *_ = min(prev.values())
    hi, worst = max((v[2], v[3]) for v in prev.values())
    return Result(sum(v[4] for v in prev.values()), Fraction(lo, divisor),
                  Fraction(hi, divisor),
                  Fraction(sum(x for x, _ in daily), divisor),
                  best, worst, tuple(m for _, m in daily))


def arrivals(dates, layers, path, delay):
    """Construct the earliest actual release of each report compatible with a path."""
    if len(layers) != len(path) or any(mask >> len(dates) for mask in path):
        raise ValueError("Wrong path dimensions")
    if type(delay) is not int or not 0 <= delay <= 365:
        raise ValueError("Delay must be an integer from 0 through 365")
    released = list(dates)
    for (target, _), mask in zip(layers, path, strict=True):
        for i in range(len(dates)):
            if not mask & (1 << i):
                released[i] = max(released[i], target.poll - GAP)
    for start, end in zip(dates, released, strict=True):
        if (end - start).days > delay:
            raise ValueError("Delay cap exceeded")
    for (target, _), mask in zip(layers, path, strict=True):
        actual = sum(1 << i for i, t in enumerate(released) if t < target.poll - GAP)
        if actual != mask:
            raise ValueError("No release calendar produces this path")
    return tuple(released)


def histories(dates, layers, delay):
    """One choice per possible first visible decision, including after the last."""
    return prod(1 + sum(0 < (t.poll - GAP - d).days <= delay for t, _ in layers)
                for d in dates)


def conflicts(dates, layers, path):
    """Report every earlier use followed by a later omission."""
    for i, (a, _) in enumerate(layers):
        for j in range(i + 1, len(layers)):
            lost = path[i] & ~path[j]
            for k, report in enumerate(dates):
                if lost & (1 << k):
                    yield report, a.poll, layers[j][0].poll


def first(layers, weight=1, separate=False):
    """First delay cap permitting a strict improvement. None if none by day 365."""
    def improves(d):
        value = solve(layers, d, weight)
        lower = value.loose if separate else value.low
        if lower >= 0:
            return False
        if lower + Fraction(2, SCALE) >= 0:
            raise ArithmeticError("Sign unresolved at current precision")
        return True

    if not improves(365):
        return None
    left, right = -1, 365
    while right - left > 1:
        middle = (left + right) // 2
        if improves(middle):
            right = middle
        else:
            left = middle
    return right


def chart(layers):
    """Horizontal scale starts at zero for both sets of bounds."""
    gray, teal, ink = "#69768a", "#006b65", "#14283d"
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 370" role="img" '
        'aria-labelledby="title desc">',
        '<title id="title">How much reporting delay would allow an improvement?</title>',
        '<desc id="desc">First delay cap in days that can lower Brier loss. '
        'The separate daily choices can contradict each other.</desc>',
        '<rect width="860" height="370" rx="9" fill="#f7f9fb"/>',
        f'<g font-family="Arial, sans-serif" fill="{ink}" font-size="16">',
        '<text x="26" y="38" font-size="22" font-weight="bold">'
        'How much reporting delay would allow an improvement?</text>',
        '<text x="26" y="66">First cap in days that permits lower Brier loss on 30 UK poll dates</text>',
    ]
    for x, color, label in [(26, gray, "Each date separately"), (268, teal, "One calendar")]:
        out.append(f'<rect x="{x}" y="88" width="21" height="11" fill="{color}"/>')
        out.append(f'<text x="{x+29}" y="100">{label}</text>')
    for label, w, y in [("Small positive weight", 0, 144),
                        ("25% weight", Fraction(1, 4), 211), ("100% weight", 1, 278)]:
        out.append(f'<text x="26" y="{y+6}">{label}</text>')
        for separate, color, shift in [(True, gray, -11), (False, teal, 11)]:
            cap = first(layers, w, separate)
            end = 214 + cap * 2.5
            out.append(f'<rect x="214" y="{y+shift-6}" width="{end-214}" '
                       f'height="12" fill="{color}"/>')
            out.append(f'<text x="{end+8}" y="{y+shift+6}" font-weight="bold">{cap}</text>')
    out.append('<path d="M214 314H814" stroke="#95a3b4"/>')
    for k in range(0, 241, 60):
        x = 214 + 2.5 * k
        out.append(f'<path d="M{x} 314v6" stroke="#95a3b4"/>')
        out.append(f'<text x="{x}" y="341" text-anchor="middle">{k}</text>')
    out.append('</g></svg>')
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", action="store_true", help="show dates behind the bounds")
    parser.add_argument("--svg", action="store_true", help="print the threshold chart")
    args = parser.parse_args()
    days = panel()
    dates = [g.poll for g in days]
    full = prepare(days)
    if args.svg:
        print(chart(full))
        return
    early = tuple(x for x in full if x[0].term < 58)
    late = tuple(x for x in full if x[0].term == 58)
    print("period   cap    histories             low          high         day by day")
    for label, layers in (("early", early), ("late", late), ("all", full)):
        for d in (0, 90, 365):
            result = solve(layers, d)
            arrivals(dates, layers, result.best, d)
            arrivals(dates, layers, result.worst, d)
            if histories(dates, layers, d) != result.count:
                raise ArithmeticError("Path count mismatch")
            print(f"{label:6} {d:5} {result.count:19}  {float(result.low):+.9f} "
                  f"{float(result.high):+.9f} {float(result.loose):+.9f}")
        print("first improvement (day by day, one history):",
              first(layers, separate=True), first(layers))
    for w in (0, Fraction(1, 4), 1):
        print(f"w={w}  lower L+wQ at 90 days {float(solve(full, 90, w).low):+.9f}"
              f"  first negative at {first(full, w)} days")
    if args.trace:
        print("early period, 365 days: report, used on, later absent on")
        for triple in conflicts(dates, early, solve(early, 365).daily):
            print(*triple)
        d = first(full)
        answer = solve(full, d)
        print("full period minimum at", d, "days: report, earliest compatible arrival")
        for a, b in zip(dates, arrivals(dates, full, answer.best, d), strict=True):
            if a != b:
                print(a, b)


if __name__ == "__main__":
    main()
