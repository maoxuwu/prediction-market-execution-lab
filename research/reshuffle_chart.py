"""Draw how moving the surprise changes the remaining forecasts."""

from research.reshuffle import OBSERVED, REORDERED, example_loss, probabilities


def chart():
    paper, ink, dim = "#fcfbf6", "#122e41", "#436074"
    teal, red, grid = "#006d68", "#b24021", "#cedadb"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="540" '
        'viewBox="0 0 1120 540" role="img" aria-labelledby="title desc">',
        '<title id="title">Move the surprise from day seven to day two</title>',
        '<desc id="desc">The forecast for A on day three falls from 75% to 50% '
        'after B wins on day two. Keeping the original forecasts reverses which '
        'sequence scores better. This is a synthetic example.</desc>',
        f'<rect width="1120" height="540" fill="{paper}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, words, size=17, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{color}" text-anchor="{anchor}">{words}</text>')

    def line(x, y, u, v, color, width=1, dash="none"):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def x(i):
        return 174 + 82 * i

    def y(p):
        return round(340 - (float(p) - 0.5) * 490, 2)

    label(35, 44, "Move B’s only win from day seven to day two", 30, ink, 700)
    label(35, 76, "Both sequences begin with the same forecasts. After the new result, the two paths diverge.", 19, dim)
    label(35, 119, "Probability of A winning", 18, ink, 700)
    for pct in (50, 60, 70, 80, 90):
        h = y(pct / 100)
        line(x(0), h, x(6), h, grid)
        label(146, h + 6, f"{pct}%", 16, dim, 400, "end")
    line(x(1), y(0.90), x(1), y(0.5), dim, 1, "4 5")
    for prefix, start, sequence, color in (("original", 0, OBSERVED, teal),
                                            ("moved", 1, REORDERED, red)):
        prob = probabilities(sequence)
        for i in range(start, 6):
            line(x(i), y(prob[i]), x(i + 1), y(prob[i + 1]), color, 3)
        for i in range(start, 7):
            svg.append(f'<circle id="{prefix}-{i + 1}" cx="{x(i)}" cy="{y(prob[i])}" '
                       f'r="5" stroke="{paper}" fill="{color}"/>')
        label(x(2), y(prob[2]) - (28 if start else 13), f"{float(prob[2]):.0%}", 17, color, 700, "middle")
        label(x(6), y(prob[6]) - 13, f"{float(prob[6])*100:g}%", 16, color, 700, "middle")

    for i in range(7):
        label(x(i), 382, str(i + 1), 16, dim, 400, "middle")
        for row, seq, color in ((420, OBSERVED, teal), (455, REORDERED, red)):
            label(x(i), row, seq[i], 21, color, 700 if seq[i] == "B" else 400, "middle")
    label(35, 382, "Day", 16, dim)
    label(35, 420, "Original", 18, teal, 700)
    label(35, 455, "Moved", 18, red, 700)
    line(721, 107, 721, 456, grid, 2)
    label(751, 119, "Mean Brier loss", 18, ink, 700)
    label(751, 149, "Lower is better", 16, dim)
    label(751, 198, "Original", 19, teal, 700)
    label(1085, 198, f"{float(example_loss(OBSERVED)):.6f}", 20, teal, 700, "end")
    line(751, 218, 1085, 218, grid)
    for row, frozen, note in ((262, True, "Keep the original forecasts"),
                               (364, False, "Update after each new result")):
        label(751, row, "Moved", 19, red, 700)
        value = example_loss(REORDERED, frozen=frozen)
        label(1085, row, f"{float(value):.6f}", 20, red, 700, "end")
        label(751, row + 32, note, 17, dim)
    line(751, 319, 1085, 319, grid)
    line(35, 480, 1085, 480, ink)
    label(35, 512, "One winner each day. The forecast for A is (1 + earlier A wins) / (2 + earlier days).", 17, dim)
    svg.extend(["</g>", "</svg>"])
    return "\n".join(svg)
