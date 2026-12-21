"""Plot the range of paired Brier differences and count changes of sign."""

from research.caps import reversals


def chart(base, changes):
    score = [t.score_only for t in changes]
    later = [t.training_only for t in changes]
    both = [t.refit for t in changes]
    groups = [("Scoring only", score), ("Training only", later), ("Score and refit", both)]
    common = sum(a > 0 and b > 0 for a, b in zip(score, both, strict=True))
    gained = reversals(base, both) - common
    lost = reversals(base, score) - common
    if not -7 < base * 10000 < 0 or any(
            not -7 < v * 10000 < 3 or not v for _, values in groups for v in values):
        raise ValueError("Check the axis and ties for these inputs")
    ink, muted, grid = "#132e40", "#425b6c", "#d2dcdb"
    teal, red, paper = "#006861", "#b94122", "#fcfbf7"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="538" '
        'viewBox="0 0 1100 538" role="img" aria-labelledby="title desc">',
        '<title id="title">How much does one hypothetical result change the ranking?</title>',
        f'<desc id="desc">Brier differences across {len(changes)} Czech Senate scenarios. '
        f'Rescoring alone changes the sign {reversals(base, score)} times. '
        f'Updating future forecasts and rescoring changes it {reversals(base, both)} times. '
        f'Updating only the training records changes it {reversals(base, later)} times.</desc>',
        f'<rect width="1100" height="538" fill="{paper}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, label, size=16, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{label}</text>')

    def line(x, y, right, end, color, width, dash="none"):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{right}" y2="{end}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def position(value):
        return round(671 + 64 * float(value) * 10000, 2)

    def label(value):
        return f"{float(value) * 10000:+.2f}".replace("-", "−")

    text(38, 47, "What changes when later elections learn from a revised result?", 30, ink, 700)
    text(38, 82, f"Czech Senate   /   {len(changes)} single changes   /   Brier difference × 10,000"
         "   /   Each line spans the lowest to highest value", 18, muted)
    text(223, 130, "Cap at 1 wins", 17, teal, 700)
    text(863, 130, "Smoothed cap wins", 17, red, 700, "end")
    text(1058, 130, "Reversals", 17, ink, 700, "end")
    for j in range(-7, 4):
        x = 671 + 64 * j
        line(x, 151, x, 381, grid if j else ink, 1 if j else 2)
        text(x, 406, str(j).replace("-", "−"), 16, muted, 400, "middle")
    x = position(base)
    line(x, 150, x, 381, ink, 2, "5 6")
    text(x, 130, "Original " + label(base), 16, ink, 700, "middle")
    for (name, values), y in zip(groups, (194, 273, 352), strict=True):
        left, right = min(values), max(values)
        text(38, y + 6, name, 19, ink, 700)
        line(position(left), y, position(min(0, right)), y, teal, 6)
        if right > 0:
            line(671, y, position(right), y, red, 6)
        for end in (left, right):
            color = teal if end < 0 else red
            edge = position(end)
            svg.append(f'<circle cx="{edge}" cy="{y}" r="6" fill="{color}" stroke="{paper}" '
                       'stroke-width="2"/>')
            text(edge, y - 15, label(end), 17, color, 700, "middle")
        text(1058, y + 7, f"{reversals(base, values)} / {len(values)}", 20, ink, 700, "end")
    line(38, 435, 1060, 435, grid, 2)
    text(38, 475, f"{common} reversals persist", 23, ink, 700)
    text(375, 475, f"{gained} appear after refitting", 23, red, 700)
    text(775, 475, f"{lost} disappears" if lost == 1 else f"{lost} disappear", 23, teal, 700)
    text(38, 509, "All three comparisons use the same scenarios. The counts measure sensitivity."
         " Actual error rates are unknown.", 17, muted)
    svg.extend(["</g>", "</svg>"])
    return "\n".join(svg)
