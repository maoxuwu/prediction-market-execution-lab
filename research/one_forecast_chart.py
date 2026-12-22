"""Probability bars for four distinct histories of the synthetic voting example."""


def draw(policy):
    ink, muted = "#102c41", "#405f71"
    colors = ("#00665e", "#a13b12", "#284d75")
    rows = (
        ((), "Vote 1", "No result yet"),
        ((0,), "Vote 2", "After adoption"),
        ((0, 0), "Vote 3", "After two adoptions"),
        ((0, 1), "Vote 3", "After adoption and a gap"),
    )
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="548" '
        'viewBox="0 0 1080 548" role="img" aria-labelledby="title desc">',
        '<title id="title">One forecast under four log scores</title>',
        '<desc id="desc">After two adoptions the forecast assigns 31.0 percent '
        'to no popular majority. After one adoption and a gap it assigns '
        '22.0 percent to that same outcome. The four inputs have not changed.</desc>',
        '<rect width="1080" height="548" fill="#f9fbfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def text(x, y, label, size, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
                   f'font-weight="{weight}" font-size="{size}">{label}</text>')

    text(38, 46, "Same four inputs, two different third forecasts", 32, weight=700)
    text(38, 81, "Each bar uses only the outcomes already known in this synthetic example.", 20, muted)
    for x, name, color in zip((38, 232, 584), ("Adoption", "Popular vote only (gap)",
                                             "No popular majority"), colors):
        svg.append(f'<rect x="{x}" y="112" width="19" height="19" fill="{color}"/>')
        text(x + 28, 129, name, 20, weight=600)

    for i, (past, stage, status) in enumerate(rows):
        y = 164 + i * 80
        if i == 2:
            svg.append('<line x1="38" x2="1042" y1="312" y2="312" stroke="#b2c9cc" stroke-width="2"/>')
        text(38, y + 21, stage, 21, weight=700)
        text(38, y + 47, status, 19, muted)
        start = 316
        for color, p in zip(colors, policy[past], strict=True):
            width = 726 * p
            svg.append(f'<rect x="{float(start):.3f}" y="{y}" width="{float(width):.3f}" '
                       f'height="56" fill="{color}"/>')
            center = round(start + width / 2)
            text(center, y + 36, f"{float(p):.1%}", 23, "#ffffff", 700, "middle")
            start += width
        if start != 1042:
            raise ValueError("Forecast probabilities must sum to one")

    text(38, 509, "The last two rows are alternatives. Percentages are rounded independently.", 19, muted)
    return "\n".join(svg + ["</g>", "</svg>", ""])
