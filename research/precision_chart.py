"""Plot row-wise bounds and two complete histories on the same scale."""

from xml.sax.saxutils import escape

from .czech_chart import INK, MUTED, PALE, RED, TEAL


def chart(original, alternative, whole, tenth):
    if not whole.lower < tenth.lower < original < tenth.upper < 0 < alternative < whole.upper:
        raise ValueError("Check the interpretation of these two reports")
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="482" '
        'viewBox="0 0 1040 482" role="img" aria-labelledby="title desc">',
        '<title id="title">Can rounding hide which forecast scored better?</title>',
        '<desc id="desc">Whole percentages permit opposite rankings. With a tenth of a '
        'percentage point, even the upper bound favours the lead model.</desc>',
        '<rect width="1040" height="482" fill="#fcfcfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def pos(x):
        return 767 + 9800 * float(x)

    def text(x, y, words, size=16, hue=INK, anchor="start", bold=False):
        weight = 700 if bold else 400
        out.append(f'<text x="{x:.1f}" y="{y}" font-size="{size}" fill="{hue}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(words)}</text>')

    def line(x, y, x2, y2, hue=PALE, width=1):
        out.append(f'<line x1="{x:.1f}" y1="{y}" x2="{x2:.1f}" y2="{y2}" '
                   f'stroke="{hue}" stroke-width="{width}"/>')

    def number(v):
        return f"{float(v):+.5f}".replace("-", "−")

    text(28, 42, "The same whole percentages can hide opposite rankings", 28, bold=True)
    text(28, 73, "Czech Senate runoffs   /   11 test elections   /   Brier loss of the lead model minus the historical rate", 17, MUTED)
    line(28, 94, 1012, 94)
    text(28, 133, "Report precision", 17, bold=True)
    text(pos(-.05), 133, "Lower loss for the lead model", 17, TEAL, bold=True)
    text(pos(.01), 133, "Higher loss", 17, RED, "middle", True)
    for i in range(-5, 3):
        x = pos(i / 100)
        guides = ((151, 364),) if i == 0 else ((193, 236), (269, 335))
        for start, end in guides:
            line(x, start, x, end, INK if i == 0 else PALE, 2 if i == 0 else 1)
        label = f"{i / 100:+.2f}".replace("-", "−") if i else "0"
        text(x, 387, label, 15, MUTED, "middle")

    for y, label, row in [(222, "Whole percentages", whole), (321, "One decimal place", tenth)]:
        text(28, y - 2, label, 20, bold=True)
        text(28, y + 23, f"{row.unique} of {row.n} forecasts fixed", 16, MUTED)
        a, b = pos(row.lower), pos(row.upper)
        line(a, y, b, y, "#c3d6dc", 14)
        for x, value in ((a, row.lower), (b, row.upper)):
            line(x, y - 9, x, y + 9, MUTED, 2)
            offset = (12 if x == b else -12) if b - a < 100 else 0
            text(x + offset, y + 33, number(value), 15, MUTED, "middle")

    x, z = pos(original), pos(alternative)
    for y in (222, 321):
        out.append(f'<circle cx="{x:.1f}" cy="{y}" r="8" fill="{TEAL}" stroke="#fff" stroke-width="2"/>')
    out.append(f'<rect x="{z-7:.1f}" y="215" width="14" height="14" fill="{RED}" stroke="#fff" stroke-width="2"/>')
    line(x, 190, x, 211, TEAL, 2)
    line(z, 190, z, 211, RED, 2)
    text(x, 182, "Archive " + number(original), 17, TEAL, "middle", True)
    text(z + 9, 182, "Alternative " + number(alternative), 17, RED, "start", True)
    text(28, 423, "Bars bound the change in loss. Each marker uses one complete history shared by all forecasts.", 17)
    line(28, 440, 1012, 440)
    text(28, 466, "Source © Český statistický úřad 2026   ·   Adapted under CC BY 4.0", 15, MUTED)
    return "\n".join(out + ["</g>", "</svg>"])
