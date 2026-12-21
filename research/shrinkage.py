"""Separate a change in the estimated hold rate from shrinkage toward 50%."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from fractions import Fraction as F
from math import fsum, lcm

from research import retention


@dataclass(frozen=True)
class Inputs:
    seat: retention.Seat
    n: int
    mass: F
    uniform: F
    local: F
    known_absence: bool = False

    def __post_init__(self):
        if type(self.known_absence) is not bool:
            raise ValueError("Non-entry must be a boolean")
        if type(self.n) is not int or self.n < 8:
            raise ValueError("Need at least eight distinct historical dates")
        if any(type(x) is not F for x in (self.mass, self.uniform, self.local)):
            raise ValueError("Use exact fractions")
        if not (0 < self.mass <= self.n and 0 <= self.uniform <= 1 and 0 <= self.local <= 1):
            raise ValueError("Invalid total weight or hold rate")

    def forecasts(self, scale):
        """Baseline, normalised local forecast, shrinkage control, raw local forecast."""
        if type(scale) not in (int, F) or scale <= 0:
            raise ValueError("Use a positive rational scale")
        if self.known_absence:
            return (F(0),) * 4

        def smooth(rate, strength):
            return (1 + strength * rate) / (2 + strength)

        t = scale * self.mass
        return (smooth(self.uniform, self.n), smooth(self.local, self.n),
                smooth(self.uniform, t), smooth(self.local, t))


def replay(rows, roster="ignore"):
    if roster not in ("ignore", "target", "refit"):
        raise ValueError("Unknown treatment of non-entry")
    rows = sorted(rows, key=lambda s: (s.day, s.margin))
    output = []
    for seat in rows:
        if seat.parliament <= 55:
            continue
        old = [s for s in rows if (seat.day - s.day).days > 14
               and not (roster == "refit" and s.day == retention.NO_ENTRY)]
        sizes = Counter(s.day for s in old)
        if len(sizes) < 8:
            raise ValueError("Insufficient history")
        # The input has at most 15 decimal places. The tests verify this round trip.
        x = F(str(seat.margin))
        hits = sum(F(s.held, sizes[s.day]) for s in old)
        weights = [F(1, sizes[s.day]) / (1 + 100 * (x - F(str(s.margin))) ** 2)
                   for s in old]
        mass = sum(weights)
        rate = sum(s.held * w for s, w in zip(old, weights, strict=True)) / mass
        absent = roster != "ignore" and seat.day == retention.NO_ENTRY
        output.append(Inputs(seat, len(sizes), mass, hits / len(sizes), rate, absent))
    return output


def scores(rows, scale):
    by_day = defaultdict(list)
    for row in rows:
        by_day[row.seat.day].append(tuple(float((p - row.seat.held) ** 2)
                                          for p in row.forecasts(scale)))
    if not by_day:
        raise ValueError("Empty scoring period")
    daily = [tuple(fsum(x) / len(batch) for x in zip(*batch)) for batch in by_day.values()]
    return tuple(fsum(x) / len(daily) for x in zip(*daily))


def term(row, size):
    """Return A+Bx and (2+Mx)^2 multiplied by the same positive integer."""
    m, r, s, y = row.mass, row.uniform, row.local, row.seat.held
    diff = m * (s - r) / size
    numer = (2 * (1 - 2*y) * diff, m * (s + r - 2*y) * diff)
    denom = (F(4), 4 * m, m * m)
    multiplier = lcm(*(a.denominator for a in numer + denom))

    def integers(poly):
        return [x.numerator * (multiplier // x.denominator) for x in poly]

    return integers(numer), integers(denom)


def multiply_add(out, first, second):
    for i, a in enumerate(first):
        for j, b in enumerate(second):
            out[i+j] += a * b


def certificate(rows):
    """Exact coefficients after removing x and the common positive denominator."""
    rows = list(rows)
    if not rows:
        raise ValueError("Empty scoring period")
    sizes = Counter(r.seat.day for r in rows)
    # Add fractions with positive denominators. P/D + A/B = (PB + DA)/(DB).
    p, d = [], [1]
    for row in rows:
        if row.known_absence:
            continue
        a, b = term(row, sizes[row.seat.day])
        new = [0] * (len(p)+2)
        multiply_add(new, p, b)
        multiply_add(new, d, a)
        den = [0] * (len(d)+2)
        multiply_add(den, d, b)
        p, d = new, den
    return tuple(p)


def chart(rows):
    """Plot two changes from the uniform baseline. Only the picture uses a grid."""
    sizes = Counter(r.seat.day for r in rows)
    data = [(float(r.mass), float(r.uniform), float(r.local), float(r.forecasts(1)[0]),
             r.seat.held, sizes[r.seat.day]) for r in rows]
    if not data or any(r.known_absence for r in rows):
        raise ValueError("Use the original panel for the figure")

    def shift(x, local):
        def one(m, r, s, b, y, n):
            p = (1 + x*m*(s if local else r)) / (2 + x*m)
            return ((p-y)**2 - (b-y)**2) / n
        return 1_000 * fsum(one(*row) for row in data) / len(sizes)

    def height(value):
        return 198 - 9*value

    def curve(local):
        return "M" + " L".join(f"{98 + 3*i} {height(shift(2**(i/48-3), local)):.2f}"
                                for i in range(241))

    teal, rust = "#006B65", "#B24319"
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 408" role="img" aria-labelledby="t d">',
        '<title id="t">What explains the lower loss?</title>',
        '<desc id="d">Both changes help at half scale. Shrinkage alone gives the larger '
        'improvement and lower loss at every positive scale on the full panel.</desc>',
        '<rect width="880" height="408" rx="10" fill="#F7F9FB"/>',
        '<g font-family="Arial, sans-serif" fill="#14283d" font-size="16">',
        '<text x="25" y="35" font-size="22" font-weight="bold">What explains the lower loss?</text>',
        '<text x="25" y="61">Change in average Brier loss × 1,000 across 30 UK poll dates. Lower is better.</text>',
    ]
    for x, label, colour in ((98, "Shrinkage alone", teal), (355, "Shrinkage and margin matching", rust)):
        out.append(f'<path d="M{x} 88h30" stroke="{colour}" stroke-width="4"/>')
        out.append(f'<text x="{x+40}" y="94">{label}</text>')
    for tick in (-15, -10, -5, 0, 5):
        y = height(tick)
        color = "#536379" if tick == 0 else "#D6DFE7"
        out.append(f'<path d="M98 {y}H818" stroke="{color}"/>')
        label = f"{tick:+}" if tick else "0"
        out.append(f'<text x="81" y="{y+5}" text-anchor="end">{label}</text>')
    out.append('<text x="818" y="217" text-anchor="end" fill="#435569">Baseline</text>')
    out.append('<path d="M386 114V344" stroke="#52657B" stroke-dasharray="4 4"/>')
    out.append('<text x="397" y="129" font-weight="bold">Half scale</text>')
    for local, color in ((False, teal), (True, rust)):
        out.append(f'<path d="{curve(local)}" fill="none" stroke="{color}" stroke-width="3.5"/>')
        value = shift(.5, local)
        y = height(value)
        out.append(f'<rect x="380" y="{y-6:.2f}" width="12" height="12" rx="6" fill="{color}"/>')
        offset = -9 if local else 24
        out.append(f'<text x="399" y="{y+offset:.2f}" fill="{color}" font-weight="bold">{value:.2f}</text>')
    for i, label in enumerate(("⅛", "¼", "½", "1", "2", "4")):
        out.append(f'<text x="{98+144*i}" y="362" text-anchor="middle">{label}</text>')
    out.append('<text x="458" y="391" text-anchor="middle">Common multiplier on historical weights</text>')
    return "\n".join([*out, "</g>", "</svg>"])


def sign_report(coeffs):
    pos = sum(x > 0 for x in coeffs)
    neg = sum(x < 0 for x in coeffs)
    if not (pos or neg):
        return "identical loss for all positive scales"
    if pos and neg:
        return f"mixed coefficients ({pos} positive, {neg} negative), no sign certificate"
    direction = "positive" if pos else "negative"
    return f"{pos+neg} nonzero coefficients, all {direction}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=F, default=F(1, 2), help="positive rational, default 1/2")
    parser.add_argument("--omit", type=date.fromisoformat, help="remove one scoring day only")
    parser.add_argument("--certify", action="store_true", help="also check all positive scales using large integers")
    parser.add_argument("--svg", action="store_true", help="print the full-panel chart")
    args = parser.parse_args()
    if args.scale <= 0:
        parser.error("scale must be positive")
    source = retention.load()
    if args.svg:
        if args.omit or args.certify or args.scale != F(1, 2):
            parser.error("the figure uses the original panel and highlights half scale")
        print(chart(replay(source)))
        return
    print("Mean daily Brier loss at scale", args.scale)
    print("Roster   Baseline   Normalised   Shrinkage   Both      Both minus shrinkage")
    for roster in ("ignore", "target", "refit"):
        rows = replay(source, roster)
        if args.omit:
            if args.omit not in {r.seat.day for r in rows}:
                parser.error("omit must be a test date")
            rows = [r for r in rows if r.seat.day != args.omit]
        b, u, c, z = scores(rows, args.scale)
        print(f"{roster:8} {b:.6f}   {u:.6f}     {c:.6f}    {z:.6f}  {z-c:+.6f}")
        if args.certify:
            print(" " * 9 + sign_report(certificate(rows)))


if __name__ == "__main__":
    main()
