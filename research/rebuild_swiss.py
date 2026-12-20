"""Reduce the licensed Swissvotes file to counts by voting day and signal."""

import argparse
import csv
import hashlib
import io
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

FIELDS = ("anr datum rechtsform init_formul dat-parl bv-pos nr-pos sr-pos "
          "nrja nrnein srja srnein volk stand annahme").split()
PROJECTION = "ddac2ee691575c36de0fa6e870bbb3e577277988d6813ad949e6348e4c6c9c01"
HEADER = "day form advice support proposals adopted popular_only".split()
FORMS = {"1": "mandatory", "2": "optional", "3": "initiative"}


def date(value):
    return datetime.strptime(value, "%d.%m.%Y").date()


def source(path):
    """Check just the fields and years that enter the study, in source order."""
    digest = hashlib.sha256()
    selected = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=";", strict=True)
        header = next(reader)
        if any(header.count(name) != 1 for name in FIELDS):
            raise ValueError("Missing or repeated Swissvotes field")
        columns = [header.index(name) for name in FIELDS]
        for row in reader:
            if not 1980 <= date(row[columns[1]]).year <= 2025:
                continue
            values = [row[j] for j in columns]
            if any("\t" in s or "\n" in s or "\r" in s for s in values):
                raise ValueError("Ambiguous field boundary")
            digest.update(("\t".join(values) + "\n").encode())
            selected.append(dict(zip(FIELDS, values)))
    if digest.hexdigest() != PROJECTION:
        raise ValueError("The 1980–2025 projection differs from the study")
    return selected


def signal(row):
    """One vote per chamber in the mean, excluding abstentions within each."""
    unknown = ("none", "-")
    position = row["bv-pos"]
    if position not in ("1", "2") or not row["nr-pos"] == row["sr-pos"] == position:
        return unknown
    try:
        days = (date(row["datum"]) - date(row["dat-parl"])).days
    except ValueError:
        return unknown
    fields = [row[key] for key in ("nrja", "nrnein", "srja", "srnein")]
    if days <= 7 or not all(s.isascii() and s.isdigit() for s in fields):
        return unknown
    a, b, c, d = map(int, fields)
    if (a - b) * (c - d) <= 0 or (a > b) != (position == "1"):
        return unknown
    numerator = a * (c + d) + c * (a + b)
    denominator = 2 * (a + b) * (c + d)
    band = "middle"
    if 3 * numerator < denominator:
        band = "low"
    if 3 * numerator > 2 * denominator:
        band = "high"
    return ("yes" if position == "1" else "no", band)


def outcome(row):
    people, cantons, final = row["volk"], row["stand"], row["annahme"]
    valid = ("3",) if row["rechtsform"] == "2" else ("0", "1")
    if people not in ("0", "1") or cantons not in valid:
        raise ValueError("Missing or inconsistent majority rule")
    passed = int(people == "1" and cantons != "0")
    if str(passed) != final:
        raise ValueError("The legal outcome does not reconcile")
    return passed, int(people) - passed


def collapse(rows):
    """A day with a direct counterproposal or tie-break is excluded as a unit."""
    if len({r["anr"] for r in rows}) != len(rows):
        raise ValueError("Duplicate proposition")
    exclude = {r["datum"] for r in rows if r["rechtsform"] in ("4", "5")}
    cells = defaultdict(Counter)
    for row in rows:
        kind = row["rechtsform"]
        if row["datum"] in exclude or kind not in FORMS:
            continue
        if kind == "3" and row["init_formul"] != "1":
            continue
        key = (date(row["datum"]), FORMS[kind], *signal(row))
        passed, extra = outcome(row)
        cells[key].update(proposals=1, adopted=passed, popular_only=extra)
    for key, counts in sorted(cells.items()):
        yield (*key, *(counts[field] for field in HEADER[4:]))


def rebuild(path):
    target = io.StringIO()
    writer = csv.writer(target, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(collapse(source(path)))
    return target.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Swissvotes dataset in CSV format")
    print(rebuild(parser.parse_args().file), end="")
