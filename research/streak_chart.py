"""Render the cumulative ceilings. The actual comparison has one unobserved result."""


def chart(history):
    rows = list(history)
    if [r.year for r in rows] != list(range(2004, 2025, 2)):
        raise ValueError("This layout needs the eleven historical dates")
    ink, muted, grid = "#142f43", "#415b6c", "#cddad9"
    teal, orange, paper = "#006f68", "#a83f22", "#fbfaf6"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="564" '
        'viewBox="0 0 1040 564" role="img" aria-labelledby="title desc">',
        '<title id="title">Upper bounds on evidence after each Czech Senate election</title>',
        '<desc id="desc">With three observed misses, even counting the void as a win '
        'gives a final ceiling of 17.21. A perfect sequence would reach 23.68. '
        'The reference for a five percent test is 20.</desc>',
        f'<rect width="1040" height="564" fill="{paper}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, text, size=15, color=ink, anchor="start", weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{text}</text>')

    def line(x, y, a, b, color, width=1, dash="none"):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def level(v):
        return round(460 - 14 * float(v), 2)

    label(36, 42, "Eleven elections with savings. How strong could the evidence be?", 26, weight=700)
    label(36, 75, "Largest valid evidence value for this exact sequence, allowing any dependence within a date.", 17, muted)
    for tick in range(0, 26, 5):
        y = level(tick)
        label(57, y + 5, str(tick), 15, muted, "end")
        if tick == 20:
            line(74, y, 795, y, orange, 2, "6 5")
            label(814, y + 5, "20   /   5% reference", 16, orange, weight=700)
        else:
            line(74, y, 795, y, grid)

    for i, row in enumerate(rows):
        label(74 + i * 72, 489, str(row.year), 14, muted, "middle")

    def series(vals, color, dash, name):
        points = [(74 + i * 72, level(v)) for i, v in enumerate(vals)]
        coords = " ".join(f"{x},{y}" for x, y in points)
        svg.append(f'<polyline points="{coords}" stroke="{color}" stroke-width="3" '
                   f'stroke-dasharray="{dash}" fill="none"/>')
        for x, y in points:
            svg.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}" stroke="{paper}"/>')
        label(814, points[-1][1] + 5, f"{float(vals[-1]):.2f}   {name}", 16, color, weight=700)

    series([r.perfect for r in rows], muted, "5 6", "All correct")
    series([r.missing_loss for r in rows], ink, "none", "Void as loss")
    series([r.missing_win for r in rows], teal, "none", "Void as win")
    line(36, 513, 1000, 513, grid)
    label(36, 544, "The two solid lines keep the same three misses. They differ only on the void race in 2016.", 16, muted)
    return "\n".join([*svg, "</g>", "</svg>"])
