"""Optional offline check against licensed Parliament results pages.

Contains Parliamentary information licensed under the Open Parliament Licence v3.0.
See research/data/README.md for source links, two row conflicts and the file layout.
"""

import argparse
import csv
import hashlib
import io
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://electionresults.parliament.uk"
GES = {55: "2010-05-06", 56: "2015-05-07", 57: "2017-06-08", 58: "2019-12-12"}
# By-election identifiers on the four Parliament period pages, in source order.
FRAME = {55: range(4532, 4553), 56: range(3930, 3940),
         57: range(3924, 3929), 58: range(3901, 3924)}
CALENDAR = "1a90404f06b6c7759c315b6bb208e8bfde0938da25827e4a7751a889871e3566"
VOID = 4532
REVIEW = 3936


def one(values, why):
    found = set(values)
    if len(found) != 1:
        raise ValueError(why)
    return found.pop()


def clean(text):
    return int(text.replace(",", ""))


class Table(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.votes, self.links, self.previous = [], [], []
        self.row = False
        self.col = 0
        self.td = False
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.row = True
            self.col = 0
            self.party, self.abbr, self.count = [], "", ""
        elif tag == "td" and self.row:
            self.col += 1
            self.td = True
        elif tag == "a":
            url = a.get("href", "").removeprefix(BASE)
            if self.td:
                if self.col == 2 and re.fullmatch(r"/political-parties/\d+", url):
                    self.party.append(int(url.rsplit("/", 1)[1]))
            elif re.fullmatch(r"/(?:parliament-periods|general-elections|constituency-areas)/\d+", url):
                self.links.append(url)
            elif a.get("rel") == "prev" and re.fullmatch(r"/elections/\d+", url):
                self.previous.append(int(url.rsplit("/", 1)[1]))

    def handle_data(self, data):
        if self.td:
            if self.col == 3:
                self.count += data
            if self.col == 2:
                self.abbr += data

    def handle_endtag(self, tag):
        if tag == "td":
            self.td = False
        elif tag == "tr" and self.row:
            self.row = False
            if self.col:
                if self.col not in (4, 5) or not re.fullmatch(r"[0-9,]+", self.count.strip()):
                    raise ValueError("row")
                self.votes.append((clean(self.count), tuple(self.party), self.abbr.strip()))


def record(body, eid, k, is_by):
    g = int(k) - 54
    t = Table(body)

    def ids(section):
        return {int(url.split("/")[-1]) for url in t.links if url.startswith("/" + section + "/")}

    area = one(ids("constituency-areas"), "area")
    if (k not in GES or ids("parliament-periods") != {k}
            or ids("general-elections") != (set() if is_by else {g})):
        raise ValueError("parliament")
    kind = "By-election" if is_by else "General election"
    date = one(re.findall(r"<h1>" + kind +
                          r" for the constituency of [^<]+ on (\d{1,2} [A-Za-z]+ \d{4})</h1>", body), "date")
    day = datetime.strptime(date, "%d %B %Y").date().isoformat()
    if is_by and not (GES[k] < day < GES.get(k+1, "2024-07-04")):
        raise ValueError("term dates")
    prev = one(t.previous, "prev") if is_by else 0
    total = clean(one(re.findall(r"\bvalid vote count of ([0-9,]+)", body), "valid"))
    gap = clean(one(re.findall(r"\bmajority of ([0-9,]+)", body), "majority"))
    # Second extraction ignores row positions, selects only party and integer votes.
    pair = re.findall(r'<td class="party[^"]*">([\s\S]*?)</td>\s*<td class="number">([\d,]+)</td>', body)
    comp = [(clean(v), tuple(map(int, re.findall(
        r'href="(?:https://electionresults\.parliament\.uk)?/political-parties/(\d+)"', p))))
            for p, v in pair]
    if comp != [(v, p) for v, p, _ in t.votes] or len(comp)<2:
        raise ValueError("table disagreement")
    votes = sorted(t.votes, key=lambda x:-x[0])
    # The council's 2016 declaration and Commons briefing agree on the margin
    # and winner. Preserve the row discrepancy. Never use by-election vote totals
    # as a predictor or change the winning party.
    if eid == 3932 and is_by and votes[0][0]-votes[1][0] != gap:
        rest = sum(v for v, _, _ in votes[1:])
        corrected = total - rest
        if (k, day, area, votes[0][1], votes[0][0]-corrected) != (56, "2016-05-05", 494, (3,), 900):
            raise ValueError("unexpected Sheffield version")
        if corrected != 14087 or gap != 9590 or total != 22581:
            raise ValueError("unconfirmed Sheffield total")
        votes[0] = (corrected, *votes[0][1:])
    # Sleaford has one missing Labour row on this version. Require both
    # the independently verified shortfall and unchanged first and second.
    if eid == 3937 and is_by and total != sum(v for v, _, _ in votes):
        deficit = total - sum(v for v, _, _ in votes)
        if (k, day, area, deficit, len(votes)) != (56, "2016-12-08", 502, 3363, 9):
            raise ValueError("unexpected Sleaford version")
        if votes[0][:2] != (17570, (1,)) or votes[1][:2] != (4426, (8,)) or total != 32834:
            raise ValueError("unconfirmed Sleaford leaders")
        if any(3 in p for _, p, _ in votes) or not 0 < deficit < votes[1][0]:
            raise ValueError("party or rank")
        votes.append((deficit, (3,), ""))
    if total != sum(v for v, _, _ in votes) or gap<=0 or votes[0][0]-votes[1][0] != gap:
        raise ValueError("count disagreement")
    parties = votes[0][1]
    short = votes[0][2].casefold()
    if short in {"ind", "independent"}:
        winner = "ind"
    elif short in {"spk", "speaker"}:
        winner = "speaker"
    else:
        winner = str(one(parties, "winning party")) if len(parties) == 1 else "unknown"
    return dict(term=k, kind="by" if is_by else "ge", eid=eid, prev=prev, day=day, area=area,
                gap=gap, valid=total, party=winner, count=len(votes),
                unknown=sum(len(p)!=1 for _, p, _ in votes),
                present=".".join(str(i) for i in sorted({i for _, p, _ in votes for i in p})))


def read_pages(folder):
    def body(name):
        return (folder / f"{name}.html").read_text(encoding="utf-8-sig")

    records = {}
    for term, frame in FRAME.items():
        page = body(f"term-{term}")
        paths = re.findall(r"""href=["'](?:https://electionresults\.parliament\.uk)?"""
                           r"""/(elections|general-elections)/(\d+)["']""", page)
        ids = [int(n) for kind, n in paths if kind == "elections"]
        founding = [int(n) for kind, n in paths if kind == "general-elections"]
        if ids != list(frame) or founding != [term - 54]:
            raise ValueError("Unexpected set of parliamentary elections")
        for eid in ids:
            by = record(body(eid), eid, term, True)
            records[eid] = by
            prev = by["prev"]
            if not 0 < prev < min(min(f) for f in FRAME.values()):
                raise ValueError("Recheck the predecessor chain")
            records[prev] = record(body(prev), prev, term, False)
    return records


def pair(by, opening):
    """No seat in this sample had a second by-election in the same Parliament."""
    term = by["term"]
    interval = date.fromisoformat(by["day"]) - date.fromisoformat(opening["day"])
    if (opening["kind"] != "ge" or by["kind"] != "by" or interval.days <= 14
            or opening["day"] != GES[term] or by["prev"] != opening["eid"]
            or (opening["term"], opening["area"]) != (term, by["area"])):
        raise ValueError("The elections do not describe the same seat and term")
    party = opening["party"]
    if not party.isdigit() or not (by["party"].isdigit() or by["party"] == "ind"):
        raise ValueError("Unresolved party")
    if not 0 < opening["gap"] < opening["valid"]:
        raise ValueError("Invalid opening margin")
    margin = Decimal(opening["gap"]) / Decimal(opening["valid"])
    return term, by["day"], f"{margin:.15f}", int(party == by["party"])


def project(records):
    rows, dates, seen, review = [], [], set(), []
    for term, frame in FRAME.items():
        for eid in frame:
            by = records[eid]
            if (term, eid) != (by["term"], by["eid"]) or (term, by["area"]) in seen:
                raise ValueError("Recheck the district and term")
            seen.add((term, by["area"]))
            opening = records[by["prev"]]
            row = pair(by, opening)
            dates.append(row[:2])
            if eid == VOID:
                continue
            if opening["party"] not in by["present"].split("."):
                review.append((eid, by["day"], opening["party"], by["count"]))
            rows.append(row)
    calendar = "".join(f"{t},{d}\n" for t, d in sorted(dates))
    if hashlib.sha256(calendar.encode("ascii")).hexdigest() != CALENDAR:
        raise ValueError("Calendar has changed")
    # Absence of a link alone cannot establish non-entry. See the council declaration.
    if review != [(REVIEW, "2016-12-01", "1", 8)]:
        raise ValueError("Check nominations again")
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("parliament", "date", "margin", "held"))
    writer.writerows(sorted(rows))
    return stream.getvalue().encode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="directory of compatible local HTML pages")
    sys.stdout.buffer.write(project(read_pages(parser.parse_args().folder)))
