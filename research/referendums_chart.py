"""Draw every possible assignment on the four informative dates."""

from fractions import Fraction as F


def chart(result):
    """One dot per labelled assignment after factoring out identical copies."""
    paper, ink, muted = "#fcfbf6", "#142e3f", "#435e70"
    red, teal, grid = "#b33a1b", "#006d64", "#c6d4d6"
    counts = result.counts
    left, right = min(counts), max(counts)
    if not (sum(counts.values()) == 36 and result.constant == 144 and
            F(-1, 1000) < left == result.observed.gain < 0 < right < F(2, 1000)):
        raise ValueError("The figure is scaled to the published Swiss example")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="535" '
        'viewBox="0 0 1120 535" role="img" aria-labelledby="title desc">',
        '<title id="title">Four dates can change which type of referendum passes</title>',
        '<desc id="desc">Each dot covers 144 assignments. The observed gain ties '
        'for the lowest value. Two of the 36 dots tie for the highest gain.</desc>',
        f'<rect width="1120" height="535" fill="{paper}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, words, size=18, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{color}" text-anchor="{anchor}">{words}</text>')

    def line(x, y, u, v, color, width=1, dash="none"):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def xpos(v):
        return round(400 + float(v) * 320000, 3)

    label(40, 47, "Only four dates let a win move between referendum types", 30, ink, 700)
    label(40, 82, "Swiss federal votes, 2010–2025. Each dot represents 144 assignments with the same gain.", 20, muted)
    label(40, 144, "Observed · 2 of 36", 20, red, 700)
    label(40, 170, f"{float(left):.6f}".replace("-", "−"), 19, red)
    label(1075, 144, "Highest · 2 of 36", 20, teal, 700, "end")
    label(1075, 170, f"{float(right):+.6f}", 19, teal, 400, "end")
    label(400, 144, "No change", 17, muted, 400, "middle")
    line(400, 155, 400, 368, ink, 1.5, "5 5")
    line(80, 368, 1040, 368, ink, 1.5)
    for i in range(-2, 5):
        x = xpos(F(i, 2000))
        line(x, 368, x, 375, ink)
        number = f"{i / 2000:+.4f}".replace("-", "−") if i else "0"
        label(x, 398, number, 17, muted, 400, "middle")
    # Keep the exact x coordinate. Move a dot up until its row has room.
    rows = []
    for value, count in sorted(counts.items()):
        x = xpos(value)
        tone = red if value == left else (muted if value < 0 else teal)
        for _ in range(count):
            i = next((j for j, last in enumerate(rows) if x - last >= 22), len(rows))
            if i == len(rows):
                rows.append(x)
            rows[i] = x
            y = 349 - 22 * i
            if y < 194:
                raise ValueError("Enlarge the dot area")
            svg.append(f'<circle cx="{x}" cy="{y}" r="9" fill="{tone}" '
                       f'stroke="{paper}" stroke-width="2"/>')
        if value in (left, right):
            line(x, 186, x, y - 19, tone, 1.5)
    label(560, 439, "Reduction in mean Brier loss from distinguishing referendum types", 19, ink, 700, "middle")
    line(40, 462, 1080, 462, grid)
    label(40, 498, "Negative values favour the daily average.", 19, muted, 700)
    label(1075, 498, "Positive values favour separate forecasts.", 19, teal, 700, "end")
    return "\n".join([*svg, "</g>", "</svg>"])
