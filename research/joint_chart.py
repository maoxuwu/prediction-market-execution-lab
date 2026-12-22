"""Make a scatter plot of the two ways of omitting the same two dates."""


def chart(full, pairs):
    ink, muted, blue, red = "#132d42", "#425e71", "#007062", "#ad3a1f"
    failed = [(drop, fixed, refit) for drop, fixed, refit in pairs if not refit.better]
    dates = sorted({day for drop, _, _ in failed for day in drop})
    if len(failed) != 3 or len(dates) != 3 or len(pairs) != 253:
        raise ValueError("This figure is for the published panel")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 640" role="img" '
        'aria-labelledby="title desc">',
        '<title id="title">Three pairs reverse the score comparison</title>',
        '<desc id="desc">The horizontal axis holds forecasts fixed. The vertical axis '
        'rebuilds the forecasts. Of 253 omitted pairs, 250 give positive Brier gains '
        'on both axes. The three reversals omit two of 28 February 2016, '
        '5 June 2016 and 9 June 2024.</desc>',
        '<rect width="1080" height="640" fill="#fcfbf6"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, txt, size=17, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{color}" text-anchor="{anchor}">{txt}</text>')

    def line(x, y, a, b, color="#cfd9d8", width=1):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" '
                   f'stroke="{color}" stroke-width="{width}"/>')

    label(44, 49, "Which two dates change the result?", 34, weight=700)
    label(45, 83, "One dot per omitted pair. Positive values favour the shared sign over independence.", 20, muted)
    label(88, 124, "Refit later forecasts", 17, weight=700)
    svg.append('<rect x="88" y="517" width="55" height="45" fill="#f9e2d9"/>')
    for i in range(5):
        x, y = 143 + i*110, 517 - i*90
        line(x, 139, x, 562, muted if i == 0 else "#cfd9d8", 1.5 if i == 0 else 1)
        line(88, y, 605, y, muted if i == 0 else "#cfd9d8", 1.5 if i == 0 else 1)
        label(x, 586, f"{i/2:g}", color=muted, anchor="middle")
        label(77, y+5, f"{i/2:g}", color=muted, anchor="end")
    label(345, 617, "Keep the original forecasts", weight=700, anchor="middle")
    for _, fixed, refit in pairs:
        x = 143 + 220000*float(fixed.brier)
        y = 517 - 180000*float(refit.brier)
        if not (88 <= x <= 605 and 139 <= y <= 562) or fixed.better != refit.better:
            raise ValueError("Review axes and classification")
        fill, radius = (blue, 3.6) if refit.better else (red, 4.3)
        svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" fill="{fill}" '
                   'fill-opacity="0.72" stroke="#fcfbf6" stroke-width="0.6"/>')
    line(643, 126, 643, 589, "#bdcbca")
    label(682, 154, "BRIER GAIN  ×  1,000", 15, muted, 700)
    label(682, 194, f"All {full.count} dates    +{float(full.brier)*1000:.3f}", 26, blue, 700)
    label(682, 227, "Each deletion leaves 21 dates.", 19)
    label(682, 276, "Three reversals", 24, red, 700)
    months = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    for i, d in enumerate(dates):
        label(682, 310 + i*28, "ABC"[i], 18, red, 700)
        label(716, 310 + i*28, f"{d.day} {months[d.month]} {d.year}", 18)
    label(682, 414, "Omitted", 16, muted, 700)
    for x, value in ((893, "Fixed"), (1018, "Refit")):
        label(x, 414, value, 16, muted, 700, "end")
    line(682, 427, 1018, 427)
    for i, (drop, fixed, refit) in enumerate(failed):
        y = 458 + 34*i
        label(682, y, " + ".join("ABC"[dates.index(d)] for d in drop), 18, weight=700)
        for x, row in ((893, fixed), (1018, refit)):
            label(x, y, f"−{abs(float(row.brier))*1000:.3f}", 18, red, 700, "end")
    line(682, 544, 1018, 544)
    label(682, 574, "Swissvotes   /   2010–2025", 16, muted)
    return "\n".join(svg + ["</g>", "</svg>"])
