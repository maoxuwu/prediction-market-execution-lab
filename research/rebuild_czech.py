"""Optional reader for local copies of the selected Czech Senate results."""

import argparse
import csv
import io
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path

from .czech import DIGEST, HALF, Race

# Each key selects https://volby.gov.cz/appdata/senat/{key}/odata/vysledky.xml
SOURCES = {
    "19961116": "d00944498884c0aee0147df47c52c4d11a0b0db0207dcb8e7c73157c82d13b70",
    "19981114": "9fa8582f4ec242b0dfadeff614745ea17c55012af83cf77b966128bc6e8cfd67",
    "20001112": "b1a0c9f4cc8064d0e1d79f28b74450a9ce6bde22c1994169f8cdc15281822a40",
    "20021025": "3fa75b1e9695a9dd0f997c14c9f9bd22801cd7b1946b919eeef9a827cab5cd5d",
    "20041105": "35c91832108cd249485957e9b8c04bb80c7b89290190bb65ca6c7cddb23c1fe7",
    "20061020": "706704d63070f9ee7189b0857788ca2b2273068895f7fcd0f3bd42dc56aa41cd",
    "20081017": "0e80052b4699d25b0d946a3b38c121d4d7aaa5270281c267cadbf640d64526f1",
    "20101015": "f62032b832b7336e9e260b5a99aaa2d69de04ba75fff3ae16260c3a26b2c2ae1",
    "20121012": "e4bc0cc8f6249f806ca2ca0e54032ac4c9e83424d15c2e82bfa6d19eb1613805",
    "20141010": "a21068d74dbc9a2438f46984a6afc424fd0580258aa3515b302a1509b160ae83",
    "20161007": "869bc23bab30b54a0242d8b567d1e7e4223c0fedd91250154bb7491786b2d4ae",
    "20181005": "b3129c75f32606b94f36930e00a64e3fbc3c42aefd4e45fdf2b5432f2ed65915",
    "20201002": "9001b28493985be138e8ffa3228e39c631369aaf0f6891df1b780163898afa16",
    "20220923": "a7c092c2946842e636e8c12a4ba660b8e56818dd99397e5765a09ce4e3cff485",
    "20240920": "8b6c9b3665168a05d27ddf089671f16a50e784524c6048220a4f8f6e9234ca2f",
}
NS = "{http://www.volby.cz/senat/}"


def turnout(node):
    result = {}
    for r in node.findall(NS + "UCAST"):
        k = int(r.attrib["KOLO"])
        total, done, valid = (int(r.attrib[s]) for s in
                              ("OKRSKY_CELKEM", "OKRSKY_ZPRAC", "PLATNE_HLASY"))
        if k not in (1, 2) or k in result or not 0 <= done <= total or valid < 0:
            raise ValueError("Invalid turnout")
        result[k] = total, done, valid
    return result


def candidate_votes(node):
    votes = {}
    for c in node.findall(NS + "KANDIDAT"):
        key = int(c.attrib["PORADOVE_CISLO"])
        first = int(c.attrib["HLASY_1KOLO"])
        second = int(c.get("HLASY_2KOLO", "0"))
        if key <= 0 or key in votes or min(first, second) < 0:
            raise ValueError("Invalid or duplicate candidate")
        votes[key] = (first, second, c.attrib["ZVOLEN_1KOLO"],
                      c.get("ZVOLEN_2KOLO", "NEZVOLEN"))
    return votes


def district(year, number, votes, totals):
    """Order once by first-round votes. Follow those same keys across rounds."""
    keys = sorted(votes, key=lambda c: -votes[c][0])
    n = totals[1][2]
    m = totals.get(2, (0, 0, 0))[2]
    if not n or sum(v[0] for v in votes.values()) != n or sum(v[1] for v in votes.values()) != m:
        raise ValueError("Valid votes do not reconcile")
    gaps = tuple(t - d for t, d, _ in (totals.get(k, (0, 0, 0)) for k in (1, 2)))
    incomplete = (year, number) == (1998, 28)
    if gaps != ((1, 1) if incomplete else (0, 0)):
        raise ValueError("Unexpected station coverage")
    leader = keys[0]
    a = votes[leader][0]
    if 2 * a > n:
        if m or incomplete or any(v[2:] != ("ZVOLEN" if k == leader else "NEZVOLEN", "NEZVOLEN")
                                  for k, v in votes.items()):
            raise ValueError("Inconsistent first-round majority")
        return None
    b = votes[keys[1]][0]
    if not a > b > 0 or any(votes[k][0] >= b for k in keys[2:]):
        raise ValueError("Expected an unambiguous top two")
    if not m or votes[leader][1] == votes[keys[1]][1]:
        raise ValueError("Missing or tied runoff")
    winner = max(keys[:2], key=lambda k: votes[k][1])
    for k, v in votes.items():
        finalist = k in keys[:2]
        if v[2] != ("2.KOLO" if finalist else "NEZVOLEN") or (not finalist and v[1]):
            raise ValueError("Runoff identity changed")
        if v[3] != ("ZVOLEN" if k == winner else "NEZVOLEN"):
            raise ValueError("Inconsistent result")
    x = F(a, a + b)
    y = F(votes[leader][1], m)
    if (year, number) == (2016, 4):
        return Race(year, x, None, "void")
    note = "partial" if incomplete else "ordinary"
    if year == 2006 and number in (8, 26, 59):
        note = "disputed"
    return Race(year, x, HALF + x - y, note)


def project(year, root):
    if root.tag != NS + "VYSLEDKY" or len(root.findall(NS + "CELKEM")) != 1:
        raise ValueError("Unexpected results structure")
    expected = range(1, 82) if year == 1996 else range(1 + (year - 1998) // 2 % 3, 82, 3)
    districts = root.findall(NS + "OBVOD")
    if sorted(int(d.attrib["CISLO"]) for d in districts) != list(expected):
        raise ValueError("Unexpected district rotation")
    totals = [turnout(d) for d in districts]
    national = turnout(root.find(NS + "CELKEM"))
    for k in (1, 2):
        by_column = zip(*(r[k] for r in totals if k in r), strict=True)
        if tuple(map(sum, by_column)) != national[k]:
            raise ValueError("Aggregate turnout mismatch")
    for node, record in zip(districts, totals, strict=True):
        race = district(year, int(node.attrib["CISLO"]), candidate_votes(node), record)
        if race is not None:
            yield race


def six(value):
    unit, fraction = divmod(round(value * 1_000_000), 1_000_000)
    return f"{unit}.{fraction:06d}"


def encode(rows):
    # Strict order preservation includes comparisons across different elections.
    rows = sorted(rows, key=lambda r: (r.year, r.lead))
    points = sorted({HALF, F(1)} | {v for r in rows for v in (r.lead, r.threshold)
                                   if v is not None})
    values = [F(six(v)) for v in points]
    if any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError("Rounding loses an ordering")
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["year", "lead", "threshold", "note"])
    for r in rows:
        writer.writerow([r.year, six(r.lead), "" if r.threshold is None else six(r.threshold), r.note])
    return stream.getvalue().encode("ascii")


def rebuild(folder):
    rows = []
    for key, expected in SOURCES.items():
        path = folder / key / "vysledky.xml"
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 185_000:
            raise ValueError(f"Unexpected input for {key}")
        content = path.read_bytes()
        if sha256(content).hexdigest() != expected:
            raise ValueError(f"Edition mismatch for {key}")
        rows.extend(project(int(key[:4]), ET.fromstring(content)))
    result = encode(rows)
    if sha256(result).hexdigest() != DIGEST:
        raise ValueError("Unexpected derived table")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    sys.stdout.buffer.write(rebuild(parser.parse_args().folder))
