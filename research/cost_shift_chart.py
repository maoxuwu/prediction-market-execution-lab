"""Render the loss curve and the two adjacent receiving intervals."""
from fractions import Fraction as F

from research.cost_shift import GUIDE, compare


def chart(lines):
    ink, muted, grid = "#122f40", "#425d6a", "#d0dcda"
    teal, red, paper = "#006b64", "#b64324", "#fbfaf6"
    moves = compare(lines)
    jump = F(8397, 14014)
    if not (moves.distance_example > 0 > moves.shifted_example
            and any(line.start == jump for line in lines)):
        raise ValueError("This figure needs the five early elections")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="548" '
        'viewBox="0 0 1100 548" role="img" aria-labelledby="title desc">',
        '<title id="title">A jump in the cost comparison at 0.59919</title>',
        '<desc id="desc">Czech Senate runoffs from 2004 through 2012. The loss gap drops inside '
        'the second of two adjacent intervals. Moving the same mass into the first interval '
        'or the second gives opposite signs for average loss.</desc>',
        f'<rect width="1100" height="548" fill="{paper}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, label, size=16, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{label}</text>')

    def path(points, color, width, dash="none"):
        data = " ".join(f"{x:.3f},{y:.3f}" for x, y in points)
        svg.append(f'<polyline points="{data}" fill="none" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}" stroke-linejoin="round"/>')

    def panel(left, right, low, high, bottom, top, ticks, levels, digits):
        def x(v):
            return left + (right - left) * (float(v) - low) / (high - low)

        def y(v):
            return 386 - 238 * (float(v) - bottom) / (top - bottom)

        for cost in ticks:
            text(x(cost), 412, f"{cost:.{digits}f}", 15, muted, anchor="middle")
        for value in levels:
            path([(left, y(value)), (right, y(value))], muted if value == 0 else grid, 1)
            text(left - 11, y(value) + 5, f"{value:.{digits}f}", 15, muted, anchor="end")
        points = []
        for line in lines:
            a, b = max(F(str(low)), line.start), min(F(str(high)), line.end)
            if a < b:
                points.extend([(x(a), y(line(a))), (x(b), y(line(b)))])
        path(points, teal, 3)
        return x, y

    text(36, 43, "A small shift can change which forecast wins", 29, weight=700)
    text(36, 74, "Czech Senate runoffs, 2004–2012     /     Five elections with equal weight", 18, muted)
    text(81, 119, "Cost gap across thresholds", 19, weight=700)
    text(764, 119, "Two places to move 9.9%", 19, weight=700)
    x, y = panel(81, 628, 0, 1, -.12, .06,
                 (0, .2, .4, .6, .8, 1), (-.12, -.08, -.04, 0, .04), 2)
    path([(x(a), y(b)) for a, b in GUIDE], red, 2.6, "7 5")
    u, v = panel(764, 1048, .598, .600, .022, .032,
                 (.598, .599, .600), (.022, .025, .028, .031), 3)
    path([(u(jump), v(.0281)), (u(jump), 163)], muted, 1.2, "4 4")
    text(u(jump), 156, f"Jump at {float(jump):.5f}", 15, muted, anchor="middle")
    for i, (value, color) in enumerate(((moves.distance_example, red), (moves.shifted_example, teal))):
        a = 764 + 142 * i
        path([(a + 3, 378), (a + 139, 378)], color, 6)
        text(a + 71, 454, f"{float(value):+.6f}", 18, color, 700, "middle")
    path([(81, 449), (119, 449)], teal, 3)
    text(131, 454, "Lead minus history", 16)
    path([(342, 449), (380, 449)], red, 3, "7 5")
    text(393, 454, "Guide for the bound", 16)
    text(81, 494, "Lower values favour the lead forecast.", 16, muted)
    text(81, 518, "Horizontal axes show the cost of a false win call.", 16, muted)
    text(906, 494, "Average gap after each move", 16, muted, anchor="middle")
    text(906, 518, "Same mean distance of 0.00495", 16, muted, anchor="middle")
    return "\n".join(svg + ["</g>", "</svg>"])
