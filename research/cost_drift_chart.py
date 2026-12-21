"""Draw period contributions and their sum for two illustrative cost levels."""

from research.cost_drift import CASES, loss


def chart(first, second):
    ink, muted, grid = "#142f40", "#415b6b", "#ccd8d9"
    teal, rust, paper = "#006a63", "#b83e22", "#fdfbf6"
    data = []
    for x, y in CASES:
        left, right = loss(first, x), loss(second, y)
        data.append((x, y, left, right, left + right))
    if any(not -0.015 < t < 0.005 for *_, t in data):
        raise ValueError("Check axis limits for these forecasts")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1110" height="508" '
        'viewBox="0 0 1110 508" role="img" aria-labelledby="title desc">',
        '<title id="title">Changing the cost of a wrong call between elections</title>',
        '<desc id="desc">Each row adds two contributions to the same eleven-election '
        'loss difference. Only the increase from 0.50 to 0.53 favours the original '
        'forecast among these four cases.</desc>',
        f'<rect width="1110" height="508" fill="{paper}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, label, size=16, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{label}</text>')

    def line(x, y, x2, y2, color, width=1, dash="none"):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def signed(x):
        return f"{float(x):+.6f}".replace("-", "−")

    def position(x):
        return round(849 + 22600 * float(x), 2)

    text(36, 46, "Why the same forecasts can trade places", 30, ink, 700)
    text(36, 77, "Loss of the upward shift minus loss of the original lead forecast. "
         "Each election has equal weight.", 18, muted)
    line(36, 101, 1074, 101, ink, 1.5)
    text(36, 132, "2004–2012", 18, ink, 700)
    text(256, 132, "2014–2024", 18, ink, 700)
    for x in (36, 256):
        text(x, 158, "Cost", 15, muted)
        text(x + 172, 158, "Contribution", 15, muted, 400, "end")
    text(510, 132, "Shift wins", 18, teal, 700)
    text(962, 132, "Original wins", 18, rust, 700, "end")
    text(1074, 158, "Total", 15, muted, 400, "end")
    for i in range(-15, 6, 5):
        x = position(i / 1000)
        line(x, 173, x, 422, muted if not i else grid, 1.5 if not i else 1)
        text(x, 160, f"{i / 1000:+.3f}".replace("-", "−") if i else "0",
             14, muted, 400, "middle")
    for i, (x, y, a, b, total) in enumerate(data):
        base = 202 + 64 * i
        color = teal if total < 0 else rust
        for start, cost, part in ((36, x, a), (256, y, b)):
            text(start, base + 6, f"{float(cost):.2f}", 20, ink, 700)
            text(start + 172, base + 6, signed(part), 19,
                 teal if part < 0 else rust, 400, "end")
        end = position(total)
        line(849, base, end, base, color, 10)
        svg.append(f'<circle cx="{end}" cy="{base}" r="7" fill="{color}" stroke="{color}"/>')
        text(1074, base + 6, signed(total), 19, color, 700, "end")
    line(36, 298, 1074, 298, muted, 1, "5 6")
    line(36, 432, 1074, 432, ink, 1.5)
    text(36, 460, "Cost is the penalty for a false win call. A missed win costs one minus that amount.",
         16, ink)
    text(36, 486, "Czech Senate runoffs   /   283 scored contests   /   Statistical data © ČSÚ 2026",
         15, muted)
    svg.extend(["</g>", "</svg>"])
    return "\n".join(svg)
