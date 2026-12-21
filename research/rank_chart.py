"""Render the three verified worst-case scores at the same scale."""

from .czech_chart import INK, MUTED, PALE, RED, TEAL


def chart(results):
    rows = {case: (count, float(score)) for case, count, score in results}
    if not -.0004 < rows["full"][1] < rows["nine"][1] < 0 < rows["eight"][1] < .0001:
        raise ValueError("The comparison changed")
    output = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="420" '
        'viewBox="0 0 1040 420" role="img" aria-labelledby="title desc">',
        '<title id="title">The ninth rank check changes the guarantee</title>',
        '<desc id="desc">A positive worst-case loss difference is possible at eight '
        'checks per test election. At nine, every valid history favours the lead model.</desc>',
        '<rect width="1040" height="420" fill="#fcfcfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, s, size=16, fill=INK, bold=False, anchor="start"):
        weight = 700 if bold else 400
        output.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
                      f'font-weight="{weight}" text-anchor="{anchor}">{s}</text>')

    def line(x, y, u, v, color=PALE, width=1):
        output.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" '
                      f'stroke="{color}" stroke-width="{width}"/>')

    def label(v, places):
        return f"{v:+.{places}f}".replace("-", "−") if v else "0"

    text(26, 42, "One more check per election can settle the comparison", 28, bold=True)
    text(26, 74, "Czech Senate runoffs   /   11 test elections   /   whole percentages and the same winners", 17, MUTED)
    line(26, 96, 1014, 96)
    text(26, 130, "Checks per election", 17, bold=True)
    text(270, 130, "Pairs", 17, bold=True, anchor="end")
    text(328, 130, "Lower loss for the lead model", 17, TEAL, True)
    text(1008, 130, "Largest change", 17, bold=True, anchor="end")
    origin = 728
    for tick in range(-4, 2):
        x = origin + 100 * tick
        line(x, 154, x, 304, INK if tick == 0 else PALE, 2 if tick == 0 else 1)
        text(x, 331, label(tick / 10000, 4), 15, MUTED, anchor="middle")
    for name, wording, y in (("eight", "Up to eight", 175),
                             ("nine", "Up to nine", 230),
                             ("full", "All available", 285)):
        count, v = rows[name]
        tone = TEAL if v < 0 else RED
        end = round(origin + 1_000_000 * v, 2)
        text(26, y + 6, wording, 18)
        text(270, y + 6, str(count), 18, anchor="end")
        line(origin, y, end, y, tone, 5)
        output.append(f'<circle cx="{end}" cy="{y}" r="7" fill="{tone}"/>')
        text(1008, y + 6, label(v, 8), 18, tone, True, "end")
    line(26, 352, 1014, 352)
    text(26, 380, "Each dot is the largest possible Brier loss difference, lead model minus historical rate.", 16)
    text(26, 404, "Checks follow a fixed order. Pair counts cover the 11 test elections only.", 16, MUTED)
    return "\n".join(output + ["</g>", "</svg>", ""])
