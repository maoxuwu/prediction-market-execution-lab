"""Render the two background densities and paired election scores as SVG."""

from .czech_chart import INK, MUTED, PALE, RED, TEAL
from .share_shape import PRIORS, intervals, overall


def chart(dates):
    if [d.year for d in dates] != list(range(2004, 2025, 2)):
        raise ValueError("Chart needs the full run of eleven elections")
    if [d.year for d in dates if d.peak * d.shelf < 0] != [2012]:
        raise ValueError("Unexpected annual reversal")
    peak, shelf, err = overall(dates)
    if not peak + err < 0 < shelf - err:
        raise ValueError("Chart requires a reversal outside the rounding bound")
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="832" '
        'viewBox="0 0 1060 832" role="img" aria-labelledby="title desc">',
        '<title id="title">Shape changes which model wins on average</title>',
        '<desc id="desc">The two priors have the same mean and variance. Across eleven '
        'Czech elections, the odds model scores better with the narrow peak and worse '
        'with the broad shelf. Only 2012 changes winner on its own.</desc>',
        '<rect width="1060" height="832" fill="#fcfcfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, label, size=16, tone=INK, bold=False, align="start"):
        weight = 700 if bold else 400
        out.append(f'<text x="{x}" y="{y}" fill="{tone}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{align}">{label}</text>')

    def line(x, y, u, v, color=PALE, thickness=1):
        out.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" '
                   f'stroke="{color}" stroke-width="{thickness}"/>')

    def rect(x, y, width, height, color):
        out.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"/>')

    def circle(x, y):
        out.append(f'<circle cx="{x}" cy="{y}" r="5.4" fill="{TEAL}"/>')

    text(44, 43, "Two priors with the same mean and variance", 28, INK, True)
    text(44, 73, "Both put half the probability above 50%. The vertical scale is density per unit share.", 18, MUTED)
    for i, prior in enumerate(PRIORS):
        x0 = 70 + i * 515
        color = (TEAL, RED)[i]
        label = ("Narrow peak", "Broad shelf")[i]
        text(x0, 112, label, 19, color, True)
        for tick in (0, 4, 8):
            y = 236 - 13 * tick
            text(x0 - 14, y + 5, tick, 14, MUTED, False, "end")
            line(x0, y, x0 + 415, y)
        pieces = list(intervals(prior))
        knots = sorted({t for a, b, _ in pieces for t in (a, b)})
        last = 236
        for a, b in zip(knots, knots[1:]):
            height = sum(w / (v - u) for u, v, w in pieces if u <= a and b <= v)
            x1, x2 = (x0 + float(z) * 415 for z in (a, b))
            y = 236 - float(height) * 13
            rect(x1, y, x2 - x1, 236 - y, ("#b5ddd6", "#f6cebe")[i])
            line(x1, last, x1, y, color, 2)
            line(x1, y, x2, y, color, 2)
            last = y
        line(x0 + 415, last, x0 + 415, 236, color, 2)
        for tick in (0, 25, 50, 75, 100):
            text(x0 + 4.15 * tick, 260, f"{tick}%", 14, MUTED, False, "middle")

    line(44, 284, 1016, 284)
    text(44, 324, "Only 2012 flips on its own. The average flips too.", 25, INK, True)
    text(44, 354, "Czech Senate runoffs. Odds score minus shift score in millionths of a CRPS unit.", 18, MUTED)
    text(145, 395, "Odds scores better", 16, MUTED, True)
    text(838, 395, "Shift scores better", 16, MUTED, True, "end")
    circle(874, 390)
    text(887, 396, "Peak", 16, TEAL, True)
    rect(952, 385, 10, 10, RED)
    text(970, 396, "Shelf", 16, RED, True)

    def as_x(micros):
        if abs(micros) > 500:
            raise ValueError("Score beyond the displayed axis")
        return round(492 + 0.70 * micros, 2)

    def signed(x):
        return f"{x:+.1f}".replace("-", "−")

    rect(35, 552, 990, 28, "#edf1f3")
    rect(35, 764, 990, 47, "#e2edee")
    for t in (-400, -200, 0, 200, 400):
        x = as_x(t)
        line(x, 434, x, 805, MUTED if not t else PALE, 1.5 if not t else 1)
        text(x, 423, str(t).replace("-", "−"), 14, MUTED, False, "middle")
    series = [(str(d.year), d.peak, d.shelf) for d in dates] + [("Average", peak, shelf)]
    for i, (name, p, q) in enumerate(series):
        y = 450 + 29 * i if i < 11 else 788
        a, b = (float(t * 1_000_000) for t in (p, q))
        x, u = as_x(a), as_x(b)
        strong = name in ("2012", "Average")
        text(50, y + 6, name, 16, INK, strong)
        line(x, y, u, y, "#708893", 2)
        circle(x, y)
        rect(u - 5, y - 5, 10, 10, RED)
        text(929, y + 6, signed(a), 16, TEAL, strong, "end")
        text(1010, y + 6, signed(b), 16, RED, strong, "end")
    out.append('</g></svg>')
    return "\n".join(out)
