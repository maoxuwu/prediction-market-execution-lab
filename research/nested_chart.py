"""Two forecasts on each initiative date in the published Swiss panel."""


def draw(reports):
    seq = [r for r in reports if r.form == "initiative"]
    hit = [i for i, r in enumerate(seq) if r.counts[1]]
    if (len(seq) != 33 or hit != [21] or seq[21].day.isoformat() != "2020-11-29"
            or seq[21].counts != (0, 1, 1)):
        raise ValueError("This figure needs the original 33 initiative dates")
    colors = {"binary": "#ac3f14", "split": "#006d65"}
    ink, muted = "#102c41", "#405f71"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="540" '
        'viewBox="0 0 1080 540" role="img" aria-labelledby="title desc">',
        '<title id="title">Popular majority without legal adoption</title>',
        '<desc id="desc">On 33 Swiss initiative dates the difference of two smoothed '
        'forecasts was zero through the 22nd date, when the event occurred. '
        'A three-state estimate assigned 0.714 percent on that date. '
        'Both estimates rose on the following date.</desc>',
        '<rect width="1080" height="540" fill="#f9fbfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, text, size=17, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
                   f'font-weight="{weight}" font-size="{size}">{text}</text>')

    def line(a, b, c, d, color="#cdd9d9", width=1):
        svg.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" '
                   f'stroke="{color}" stroke-width="{width}"/>')

    def scale(i):
        return 96 + 19*i

    label(40, 48, "Subtraction gave zero until after the first miss", 31, weight=700)
    label(40, 82, "Estimated chance of a popular majority without legal adoption, per drafted initiative", 19, muted)
    line(42, 119, 77, 119, colors["binary"], 4)
    label(90, 125, "Subtract two estimates", 18, colors["binary"], 700)
    line(335, 119, 370, 119, colors["split"], 4)
    label(383, 125, "Reserve half a count", 18, colors["split"], 700)
    svg.append(f'<rect x="{scale(21)-10}" y="157" width="20" height="279" fill="#f7e3b1"/>')
    for j in range(4):
        y = 425 - 85*j
        line(87, y, 715, y)
        label(72, y+6, f"{j/2:.1f}%", color=muted, anchor="end")
    for i in (0, 5, 10, 15, 21, 26, 32):
        label(scale(i), 462, str(i+1), 17, ink if i == 21 else muted,
              700 if i == 21 else 400, "middle")
    label(400, 505, "Voting date in order  ·  March 2010 to November 2025", 17, muted, anchor="middle")
    for model, color in colors.items():
        points = [(scale(i), 425 - 17000*float(r.probabilities(model)[2]))
                  for i, r in enumerate(seq)]
        path = "M" + " L".join(f"{x} {y:.3f}" for x, y in points)
        svg.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="3"/>')
        for i, (x, y) in enumerate(points):
            marker = 7 if i == 21 else 3
            svg.append(f'<circle cx="{x}" cy="{y:.3f}" r="{marker}" fill="{color}"/>')
    line(752, 150, 752, 474)
    label(790, 179, "DATE 22", 16, muted, 700)
    label(790, 214, "29 November 2020", 25, ink, 700)
    label(790, 254, "One of two initiatives won", 19)
    label(790, 280, "a popular majority but", 19)
    label(790, 306, "failed the cantonal test.", 19)
    for i, (model, caption) in enumerate((("binary", "Subtract"), ("split", "Reserve"))):
        p = seq[21].probabilities(model)[2]
        label(790, 370+i*52, caption, 19, colors[model], 700)
        label(1038, 370+i*52, f"{100*float(p):.3f}%", 24, colors[model], 700, "end")
    label(790, 505, "Source  ·  Swissvotes", 16, muted)
    return "\n".join(svg + ["</g>", "</svg>"])
