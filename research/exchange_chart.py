"""Draw the three cumulative paths on a shared logarithmic scale."""

from math import log10


def chart(series):
    if not series or any(min(row[1:]) <= 0 for row in series):
        raise ValueError("Need positive paths")
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="940" height="522" '
        'viewBox="0 0 940 522" role="img" aria-labelledby="title desc">',
        '<title id="title">Change the assumption about who wins together</title>',
        '<desc id="desc">A conditional score rises above 350 million. With only equal '
        'win rates, its rescaled value is bounded above by about ten to the minus 21. '
        'A separate contrast between the two ends finishes at 2.43.</desc>',
        '<rect width="940" height="522" fill="#faf9f5"/>',
        '<g font-family="Arial, sans-serif" fill="#152d3a">',
    ]

    def text(x, y, value, size=15, colour="#152d3a", anchor="start", weight=400):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{colour}" '
                   f'font-size="{size}" font-weight="{weight}">{value}</text>')

    def height(log_value):
        return round(190 - 12 * log_value, 2)

    text(34, 32, "One set of forecasts, two assumptions", 23, weight=700)
    text(34, 55, "Czech Senate runoffs   /   Cumulative products   /   Each grid step is a factor of 1,000", 15)
    for power in range(-21, 10, 3):
        y = height(power)
        label = "1" if power == 0 else "10" + str(power).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
        colour = "#71858d" if power == 0 else "#d1d8d5"
        out.append(f'<path d="M93 {y}H710" stroke="{colour}"/>')
        text(82, y + 5, label, 15, "#3f5661", "end")

    rows = [("Start", 1, 1, 1, 1, 1), *series]
    x = [round(93 + i * 617 / len(series), 2) for i in range(len(rows))]
    for pos, row in zip(x, rows):
        text(pos, 475, row[0], 14, "#435d66", "middle")
    lines = ((1, "#00685e", "", "Uniform winner lists", ".3g"),
             (5, "#234d9c", "", "End-group contrast", ".3g"),
             (3, "#9c3e17", ' stroke-dasharray="8 5"', "Rescaling ceiling", ".3g"))
    for index, colour, dash, name, fmt in lines:
        y = [height(log10(r[index])) for r in rows]
        points = " ".join(f"{p},{q}" for p, q in zip(x, y))
        out.append(f'<polyline points="{points}" stroke="{colour}" stroke-width="3" '
                   f'fill="none" stroke-linejoin="round"{dash}/>')
        for a, b in zip(x[1:], y[1:]):
            out.append(f'<circle cx="{a}" cy="{b}" r="3.5" fill="{colour}"/>')
        text(731, y[-1] - 5, name, 16, colour, weight=700)
        value = format(float(rows[-1][index]), fmt)
        if "e" in value:
            number, exponent = value.split("e")
            value = number + " × 10" + str(int(exponent)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
        text(731, y[-1] + 17, value, 18, colour)
    text(34, 506, "2016 uses the less favourable completion. The dashed line is an upper bound on a rescaled score.", 14)
    out.extend(("</g>", "</svg>"))
    return "\n".join(out)
