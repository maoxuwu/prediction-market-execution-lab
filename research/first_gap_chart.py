"""Draw the exact cumulative envelope up to the first recorded gap."""


def draw(rows, index, lag):
    if index is None or not 0 < index < len(rows):
        raise ValueError("Expected an observed first gap after the first day")
    part = rows[:index + 1]
    low = [0] + [float(r.by_low) for r in part]
    high = [0] + [float(r.by_high) for r in part]
    n = len(part)
    maximum = 0.30
    if n != 22 or not 0.08 < high[-1] - low[-1] or high[-1] > maximum:
        raise ValueError("This layout is for the 22-date initiative example")
    left, right, top, bottom = 110, 814, 134, 458
    ink, muted, teal, copper = "#122d40", "#406073", "#00675f", "#a23d17"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="600" '
        'viewBox="0 0 1080 600" role="img" aria-labelledby="title desc">',
        '<title id="title">Chance of a first gap by each initiative date</title>',
        f'<desc id="desc">With a {lag}-day reporting lag, the range reaches '
        f'{low[-1]:.2%} to {high[-1]:.2%} by voting date {n}. '
        'The band allows dependence within each date.</desc>',
        '<rect width="1080" height="600" fill="#f9fbfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, message, size, color=ink, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{message}</text>')

    def height(p):
        return bottom - p * (bottom - top) / maximum

    def position(i):
        return left + (right - left) * i // n

    def steps(values):
        points = [(left, bottom)]
        for i, p in enumerate(values[1:], 1):
            points.extend(((position(i), height(values[i - 1])), (position(i), height(p))))
        return points

    def points(data):
        return " ".join(f"{x},{y:.3f}" for x, y in data)

    label(44, 49, "Chance of at least one gap by each voting date", 33, weight=700)
    label(44, 86, f"Swiss initiatives from 2010 until the first gap in 2020   /   {lag}-day lag",
          22, muted)
    for pct in (0, 10, 20, 30):
        y = round(height(pct / 100))
        svg.append(f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" '
                   'stroke="#c3d1d2" stroke-width="1.5"/>')
        label(89, y + 7, f"{pct}%", 21, muted, anchor="end")

    area = steps(high) + steps(low)[::-1]
    svg.append(f'<polygon points="{points(area)}" fill="#c9e6df"/>')
    for values, tone, name in ((high, copper, "Upper bound"), (low, teal, "Lower bound")):
        line = "M" + points(steps(values))
        svg.append(f'<path d="{line}" fill="none" stroke="{tone}" stroke-width="3.5"/>')
        y = height(values[-1])
        svg.append(f'<rect x="{right-5}" y="{y-5:.3f}" width="10" height="10" fill="{tone}"/>')
        label(846, round(y) - 7, f"{values[-1]:.2%}", 31, tone, 700)
        label(846, round(y) + 22, name, 21, muted)

    for i in (0, 4, 8, 12, 16, 20, 22):
        label(position(i), 492, i, 21, muted, anchor="middle")
    label(462, 531, "Voting dates completed", 22, ink, 600, "middle")
    label(44, 574, "The bounds use the same forecast for each proposal and allow linked outcomes.",
          21, muted)
    return "\n".join(svg + ["</g>", "</svg>", ""])
