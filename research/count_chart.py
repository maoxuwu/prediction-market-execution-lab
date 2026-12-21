"""Draw the two loss changes on a shared scale for each test election."""

from .czech_chart import INK, MUTED, PALE, RED, TEAL


def chart(dates):
    if [d.year for d in dates] != list(range(2004, 2025, 2)):
        raise ValueError("Need all eleven elections in order")
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="654" '
        'viewBox="0 0 1060 654" role="img" aria-labelledby="title desc">',
        '<title id="title">The count score improves more often than the majority score</title>',
        '<desc id="desc">With one shared earlier election, the count distribution '
        'scored better in ten elections. The majority probability scored worse in all eleven.</desc>',
        '<rect width="1060" height="654" fill="#fcfcfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, label, size=16, color=INK, bold=False, align="start"):
        weight = 700 if bold else 400
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{weight}" text-anchor="{align}">{label}</text>')

    def line(x, y, u, v, tone=PALE, w=1):
        out.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" '
                   f'stroke="{tone}" stroke-width="{w}"/>')

    def sign(value, decimals):
        return f"{float(value):+.{decimals}f}".replace("-", "−") if value else "0"

    def position(v):
        if not -.04 <= float(v) <= .05:
            raise ValueError("Difference outside plot bounds")
        return round(397 + 6800 * float(v), 3)

    def mark(x, y, square):
        if square:
            out.append(f'<rect x="{x-6:.3f}" y="{y-6}" width="12" height="12" fill="{RED}"/>')
        else:
            out.append(f'<circle cx="{x}" cy="{y}" r="6.5" fill="{TEAL}"/>')

    text(28, 43, "Sharing improves the count score in 10 elections, the majority score in none", 26, bold=True)
    text(28, 75, "Czech Senate runoffs   /   Change in squared loss, shared election minus independent races", 17, MUTED)
    line(28, 96, 1032, 96)
    text(28, 134, "Year", 16, bold=True)
    text(115, 134, "Lower loss with sharing", 16, bold=True)
    text(737, 134, "Higher loss with sharing", 16, bold=True, align="end")
    mark(796, 128, False)
    text(810, 134, "All cutoffs", 16, TEAL, True)
    mark(936, 128, True)
    text(950, 134, "Majority", 16, RED, True)

    for step in range(-4, 6):
        x = position(step / 100)
        line(x, 153, x, 516, INK if not step else PALE, 2 if not step else 1)
        text(x, 542, sign(step / 100, 2), 14, MUTED, align="middle")

    for i, date in enumerate(dates):
        y = 170 + 33 * i
        a, b, _ = date.losses
        c, d, _ = date.majority
        left, right = position(b - a), position(d - c)
        text(28, y + 5, str(date.year), 16)
        line(left, y, right, y, "#aababe", 2)
        mark(left, y, False)
        mark(right, y, True)
        text(887, y + 5, sign(b - a, 5), 16, TEAL, align="end")
        text(1025, y + 5, sign(d - c, 5), 16, RED, align="end")
    line(28, 562, 1032, 562)
    text(28, 593, "Both models give every first-round leader the same probability of winning.", 18, bold=True)
    text(28, 624, "The circles average all possible cutoffs. Squares use just one cutoff, a strict majority of the runoffs.", 17, MUTED)
    return "\n".join(out + ["</g>", "</svg>", ""])
