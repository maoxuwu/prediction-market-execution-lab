"""Generate the two aligned plots in docs/czech.md from the replay."""

from xml.sax.saxutils import escape

INK = "#142f43"
MUTED = "#415b6c"
TEAL = "#006f68"
RED = "#a83f22"
PALE = "#d5e1e4"


def chart(scores):
    rows = list(scores)
    if len(rows) != 11:
        raise ValueError("This layout requires eleven elections")
    body = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="620" '
        'viewBox="0 0 1040 620" role="img" aria-labelledby="title desc">',
        '<title id="title">Czech Senate runoffs, 2004–2024</title>',
        '<desc id="desc">In all eleven elections the average forecast was below the '
        'observed win rate. In seven the Brier score was lower than the historical '
        'baseline. The biggest reduction was in 2020.</desc>',
        '<rect width="1040" height="620" fill="#fcfcfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]
    add = body.append

    def text(x, y, content, size=16, color=INK, anchor="start", bold=False):
        weight = 700 if bold else 400
        add(f'<text x="{x:.1f}" y="{y}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(content)}</text>')

    def line(x1, y1, x2, y2, color=PALE, width=1):
        add(f'<line x1="{x1:.1f}" y1="{y1}" x2="{x2:.1f}" y2="{y2}" '
            f'stroke="{color}" stroke-width="{width}"/>')

    def point(x, y, observed):
        if observed:
            add(f'<rect x="{x-5.5:.1f}" y="{y-5.5}" width="11" height="11" fill="{INK}"/>')
        else:
            add(f'<circle cx="{x:.1f}" cy="{y}" r="6" fill="#fcfcfa" '
                f'stroke="{TEAL}" stroke-width="3"/>')

    def share(p):
        return 115 + (float(p) - .55) * 930

    def loss(d):
        return 828 + float(d) * 3150

    text(28, 40, "Below the win rate in all 11 elections. Lower Brier loss in 7.", 28, bold=True)
    text(28, 69, "Czech Senate runoffs   /   2004–2024   /   One row per regular election", 17, MUTED)
    line(28, 88, 1012, 88)
    text(28, 122, "Year", 18, bold=True)
    text(115, 122, "First-round leaders who won", 19, bold=True)
    text(576, 122, "Change in Brier loss", 19, bold=True)
    point(122, 148, False)
    text(138, 154, "Mean forecast", 16, TEAL)
    point(285, 148, True)
    text(300, 154, "Observed rate", 16)
    text(576, 154, "Lead model minus historical rate", 16, MUTED)
    for tick in (55, 65, 75, 85, 95):
        x = share(tick / 100)
        line(x, 193, x, 561)
        text(x, 184, str(tick) + "%", 15, MUTED, "middle")
    for tick in (-8, -6, -4, -2, 0, 2):
        x = loss(tick / 100)
        line(x, 193, x, 561, MUTED if tick == 0 else PALE, 1.5 if tick == 0 else 1)
        label = "0" if not tick else f"{tick/100:+.2f}".replace("-", "−")
        text(x, 184, label, 15, MUTED, "middle")
    for index, row in enumerate(rows):
        y = 207 + 34 * index
        text(28, y + 6, str(row.year), 17, bold=True)
        a, b = share(row.q_mean), share(row.rate)
        line(a, y, b, y, "#9ab5bc", 3)
        point(a, y, False)
        point(b, y, True)
        hue = TEAL if row.change < 0 else RED
        line(loss(0), y, loss(row.change), y, hue, 13)
        number = f"{float(row.change):+.4f}".replace("-", "−")
        text(1009, y + 6, number, 17, hue, "end", bold=True)
    line(28, 574, 1012, 574)
    text(28, 601, "Source © Český statistický úřad 2026   ·   Adapted under CC BY 4.0", 15, MUTED)
    text(1012, 601, "Negative change favours the lead model", 16, TEAL, "end", True)
    body.extend(["</g>", "</svg>"])
    return "\n".join(body)
