"""Optional rebuild from pinned election tallies. No network or accounts."""

import csv
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from research.rebuild_farrer import digest

TALLIES = {
    2014: ("15048207", "64c7c27dffc11f0a68698c294c4ed1168bf9aa4e2b4b7a8b236d1237b9e0a07a"),
    2018: ("15048208", "3d29cacc4f331c7c79caab7c0ded45db35c4f4a822fdc70cb80181fbc39ad003"),
    2022: ("15101509", "b4dd25ea4dbf5244c7a52c3f51f1f5ce9cd83a23d37f02e69d7617707135206d"),
    2026: ("15162288", "2a3325399391c379e6e40c0a5096379de75f612e0b290ea223b792f18d75a755"),
}
# Normalize two renamings. Merge or transfer jurisdictions only for the 2026 comparison.
NAMES = {"강원특별자치도": "강원도", "전북특별자치도": "전라북도"}
MERGED = "전남광주통합특별시"
DAEGU, NORTH = "대구광역시", "경상북도"
EARLY = ("관내사전투표", "관외사전투표")
TYPES = (*EARLY, "선거일투표", "거소투표", "잘못투입·구분된투표지")


def clean(value):
    return "".join(value.split())


def number(text):
    if text in ("", "-"):
        return 0
    return int(text.replace(",", ""))


def old(path, year):
    cols = "CDEFGH" if year == 2018 else "ABCDEF"
    with ZipFile(path) as z:
        texts = [
            "".join(t.text or "" for t in e.iterfind(".//{*}t"))
            for e in ET.fromstring(z.read("xl/sharedStrings.xml"))
        ]
        with z.open("xl/worksheets/sheet1.xml") as f:
            for _, row in ET.iterparse(f, events=("end",)):
                if not row.tag.endswith("}row"):
                    continue
                cells = {}
                for c in row.findall("{*}c"):
                    col = c.get("r").rstrip("0123456789")
                    if len(col) == 1 and col in cols:
                        v = c.findtext("{*}v", "")
                        cells[col] = clean(texts[int(v)] if c.get("t") == "s" else v)
                region, district, location, kind, n, votes = (cells.get(k, "") for k in cols)
                row.clear()
                if (kind or location) in TYPES:
                    yield region, district, kind or location, number(n), number(votes)


def current(path):
    totals = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        next(rows)
        for row in rows:
            *key, name, value = map(clean, row)
            if name in ("선거인수", "투표수"):
                unit = totals.setdefault(tuple(key), {})
                if name in unit:
                    raise ValueError("duplicate total")
                unit[name] = number(value)
    for (region, district, location, kind), x in totals.items():
        yield region, district, kind or location, x["선거인수"], x["투표수"]


def rates(rows, year):
    data = Counter()
    for region, district, kind, n, votes in rows:
        if kind not in TYPES:
            raise ValueError("unexpected vote category")
        area = NAMES.get(region, region)
        targets = [("original", area)]
        if year != 2026:
            if area in ("광주광역시", "전라남도"):
                targets.append(("aligned", MERGED))
            if area in (DAEGU, NORTH):
                targets.append(("aligned", DAEGU if district == "군위군" else area))
        for key in targets:
            data[key, "eligible"] += n
            data[key, "early"] += n if kind in EARLY else 0
            data[key, "cast"] += votes
    for basis, area in sorted({k for k, _ in data}):
        n, early, cast = [data[(basis, area), k] for k in ("eligible", "early", "cast")]
        if not 0 < early <= cast < n:
            raise ValueError("invalid aggregate")
        # Divide once, after grouping by the comparison geography.
        yield year, basis, area, *(f"{float(Fraction(100 * x, n)):.8f}" for x in (early, cast))


def panel(folder, output):
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["year", "basis", "area", "advance_pct", "final_pct"])
    for year, (alias, expected) in TALLIES.items():
        path = folder / alias
        if digest(path).hex() != expected:
            raise ValueError(f"unexpected {year} file")
        result = list(rates(current(path) if year == 2026 else old(path, year), year))
        if len(result) != (16 if year == 2026 else 20):
            raise ValueError("region coverage")
        writer.writerows(result)


if __name__ == "__main__":
    panel(Path(sys.argv[1]), sys.stdout)
