"""Draw the low-cap region and every leave-one-election-out check."""

from math import log10


def chart(full, omitted, refits):
    ink, muted, grid = "#13313b", "#465e65", "#d4dedc"
    blue, orange, paper = "#006b70", "#ad421c", "#fbfaf6"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="554" '
        'viewBox="0 0 1024 554" role="img" aria-labelledby="title desc">',
        '<title id="title">How the evidence depends on a correlation limit</title>',
        '<desc id="desc">The full curve first falls below 160 at 0.08. '
        'After leaving out 2020 it first falls below at 0.04. '
        'Removing 2016 leaves the highest passing limit of 0.08.</desc>',
        f'<rect width="1024" height="554" fill="{paper}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, text, size=15, color=ink, anchor="start", weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{text}</text>')

    def line(x, y, u, v, color=grid, width=1, dash="none"):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def dot(x, y, color, rad=4, fill=None):
        svg.append(f'<circle cx="{x}" cy="{y}" r="{rad}" fill="{fill or color}" '
                   f'stroke="{color}" stroke-width="2"/>')

    label(32, 40, "Removing 2020 moves the first miss from 0.08 to 0.04", 26, weight=700)
    label(32, 67, "Czech Senate runoffs     /     11 test elections     /     Absolute correlation between pairs of districts", 16, muted)
    line(32, 88, 992, 88)
    line(640, 109, 640, 493)
    label(32, 120, "Peak evidence factor", 20, weight=700)
    label(32, 143, "Log scale", 14, muted)
    for x, color, name in ((155, blue, "All elections"), (345, orange, "Refit without 2020")):
        line(x, 138, x + 29, 138, color, 3, "6 3" if color == orange else "none")
        dot(x + 14, 138, color, 3)
        label(x + 39, 143, name, 15, color, weight=700)

    def at(x):
        return round(438 - 82 * (log10(float(x)) - 1), 2)

    for t in (10, 100, 1000, 10000):
        y = at(t)
        label(87, y + 5, f"{t:,}", 14, muted, "end")
        line(99, y, 589, y)
    line(99, at(160), 589, at(160), ink, 1.5, "4 4")
    label(596, at(160) + 5, "160", 14, weight=700)
    for i in range(0, 11, 2):
        label(100 + 48 * i, 463, f"{i / 100:.2f}", 14, muted, "middle")
    for path, color, dash in ((full, blue, "none"), (omitted, orange, "7 5")):
        points = [(100 + 48 * i, at(row.peak)) for i, row in enumerate(path[:11])]
        coords = " ".join(f"{x},{y}" for x, y in points)
        svg.append(f'<polyline points="{coords}" stroke="{color}" stroke-width="3" '
                   f'stroke-dasharray="{dash}" fill="none"/>')
        for (x, y), row in zip(points, path):
            dot(x, y, color, 4, color if row.peak >= 160 else paper)
    label(340, 489, "Correlation limit", 15, ink, "middle", 700)

    label(666, 120, "Remove one election", 20, weight=700)
    label(666, 143, "Last limit before the first miss", 15, muted)
    for i in range(0, 9, 2):
        x = 746 + i * 27
        line(x, 173, x, 467)
        label(x, 489, f"{i / 100:.2f}", 14, muted, "middle")
    line(935, 173, 935, 467, blue, 1.2, "3 4")
    for i, (year, cap) in enumerate(refits):
        y = 180 + 20 * i
        color = orange if year == 2020 else blue if year == 2016 else muted
        label(666, y + 5, str(year), 14, color, weight=700 if color != muted else 400)
        x = 746 + int(2700 * cap)
        line(746, y, x, y, color, 1.6)
        dot(x, y, color, 3)
    line(32, 508, 992, 508)
    label(32, 535, "Filled dots on the left reach 160. Only the first 11 of 101 limits are shown. Each refit also removes the year from training.", 15, muted)
    svg.extend(("</g>", "</svg>"))
    return "\n".join(svg)
