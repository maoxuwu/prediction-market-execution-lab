"""Offline audit of the Farrer example. Supply local copies only. See research/data/README.md."""

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from math import fsum
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

NIGHT = "d45f0ce45dadffddda9ad095df0d95625920d67ab6d6b2f5d51f22c7a266a975"
FINAL = "49a9c2abede1faf7e5210d19b47320ac0c9d73c252674ab3e68cea3a4d8c823b"
# Zero-based row groups containing the YES/NO pair. Checked by scanning both whole files.
HOURS = {
    9: ("086a6a434f1bbbb99d30ccf40573a6238a1c0ca855d008dc05b5c89f2afb6afd", (32, 45)),
    10: ("4b0b5e0d4686bccf63b67fbe16c1cc85fab04a1bb0e018f80d75bc266ff597c6", (33, 47)),
}
TOKEN_HASHES = (
    "99a4296d6149fb128b0e744eabf3bb1ef00b2b2da83fe4381a35460a3b7ca1de",
    "966c7c4ab85640cc956d1d05283973c2fb74057305108ef3fd17bad578817184",
)
START = datetime(2026, 5, 9, 8, tzinfo=timezone.utc)


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.digest()


def read(path):
    with ZipFile(path) as archive:
        raw = archive.read("xml/aec-mediafeed-results-detailed-verbose-31633.xml")
    xml = ElementTree.fromstring(raw)
    for element in xml.iter():
        element.tag = element.tag.split("}")[-1]
    stamp = datetime.fromisoformat(xml.attrib["Created"])
    if stamp.strftime("%Y%m%d%H%M%S") != path.stem[-14:]:
        raise ValueError("edition clock")
    (seat,) = xml.findall(".//House/Contests/Contest")
    return int((stamp - datetime(2026, 5, 9, 18)).total_seconds()), seat


def by_id(parent, tag):
    return {e.find(tag + "Identifier").attrib["Id"]: e for e in parent.findall(tag)}


def votes(elem):
    return {k: int(c.findtext("Votes")) for k, c in by_id(elem, "Candidate").items()}


def read_count(path, a, b):
    stamp, seat = read(path)
    for tag in ("FirstPreferences", "TwoCandidatePreferred"):
        local = seat.find(tag)
        if local.get("Restricted") == "true" or any(
            int(x.text)
            for x in local.findall("Candidate/VotesByType/Votes")
            if x.get("Type") != "Ordinary"
        ):
            return None
    totals = votes(local)
    if set(totals) != {a, b}:
        raise ValueError("provisional pair changed")
    state = {}
    for i, p in by_id(seat.find("PollingPlaces"), "PollingPlace").items():
        fp = votes(p.find("FirstPreferences"))
        tcp = votes(p.find("TwoCandidatePreferred"))
        state[i] = (sum(fp.values()), fp[a] - fp[b], sum(tcp.values()), tcp[a])
    if (sum(x[2] for x in state.values()), sum(x[3] for x in state.values())) != (
        sum(totals.values()),
        totals[a],
    ):
        raise ValueError("station totals")
    return stamp, state


def forecast(state, past, extra):
    """Only current ordinary votes and a fixed pre-count frame are passed in."""
    counted = sum(x[2] for x in state.values())
    y = sum(x[3] for x in state.values())
    u = y / counted
    present = {i for i, (n, _, _, _) in state.items() if n}
    fp = {i: 0.5 + diff / (2 * n) for i, (n, diff, _, _) in state.items() if n}
    known = sum(state[i][2] for i in present)
    offset = u - fsum(fp[i] * state[i][2] for i in present) / known if known else 0
    pending = {
        i: (min(1, max(0, fp[i] + offset)) if known else u, fp[i], state[i][0])
        for i in present
        if not state[i][2]
    }
    mass = sum(n for _, _, n in pending.values())
    corrected = fsum(d * n for d, _, n in pending.values())
    turnout = (10000 + sum(state[i][0] for i in present)) / (10000 + sum(past[i] for i in present))
    unseen = extra + sum(past[i] for i, (n, _, t, _) in state.items() if not n and not t)
    other = unseen * min(1.25, max(0.50, turnout))
    left = other + mass
    mu = (other * u + corrected) / left
    hurdle = (0.5 * (left + counted) - y) / left
    return [u, mu, hurdle, counted / (counted + left)], pending, corrected / mass if mass else None


def loss(rows):
    """Volume and mean absolute errors in this release. No individual station histories."""
    weight = sum(row[0] for row in rows)
    scores = [
        fsum(row[0] * abs(row[j] - row[1]) for row in rows) / weight for j in range(2, len(rows[0]))
    ]
    return [len(rows), weight, *[round(x, 12) for x in scores]]


def tally(folder):
    files = sorted(
        (p for p in folder.glob("*20260509*.zip") if "20260509175948" <= p.stem[-14:] < "20260510"),
        key=lambda p: p.stem[-14:],
    )
    (final,) = folder.glob("*20260603090110.zip")
    if len(files) != 241 or sha256(b"".join(map(digest, files))).hexdigest() != NIGHT:
        raise ValueError("count inputs")
    _, zero = read(files[0])
    first = zero.find("FirstPreferences")
    order = {int(e.findtext("BallotPosition")): k for k, e in by_id(first, "Candidate").items()}
    # The first unrestricted pair, in increasing matched contract ID order.
    a, b = order[2], order[8]
    past = {
        i: int(e.find("FirstPreferences/Formal/Votes").get("Historic"))
        for i, e in by_id(zero.find("PollingPlaces"), "PollingPlace").items()
    }
    extra = int(first.find("Formal/Votes").get("Historic")) - sum(past.values())
    editions = []
    named = []
    batches = []
    previous = prior = waiting = None
    seen = set()
    for j, path in enumerate(files[1:], 1):
        row = read_count(path, a, b)
        if not row:
            if j < 91:
                raise ValueError("gap")
            break
        stamp, state = row
        new = {i for i, x in state.items() if x[2]} - seen
        seen.update(new)
        if new and prior:
            params, pending, _ = prior
            subset = [
                (state[i][2], state[i][3] / state[i][2], params[0], *pending[i][:2])
                for i in new
                if i in pending
            ]
            if subset:
                named.append(loss(subset))
        if new and waiting:
            n = sum(state[i][2] for i in new)
            batches.append(loss([(n, sum(state[i][3] for i in new) / n, *waiting)]))
            waiting = None
        if sum(x[2] > 0 for x in state.values()) < 3 or sum(x[2] for x in state.values()) < 300:
            prior = None
            continue
        prior = forecast(state, past, extra)
        if state != previous:
            params, _, mix = prior
            editions.append([j, stamp + 60, *[round(x, 14) for x in params]])
            if waiting is None and mix is not None:
                waiting = (params[0], mix)
        previous = state
    if digest(final).hex() != FINAL:
        raise ValueError("terminal input")
    result = votes(read(final)[1].find("TwoCandidatePreferred"))
    if set(result) != {a, b}:
        raise ValueError("different final pair")
    return editions, named, batches, round(result[a] / sum(result.values()), 14)


def feed(f, hour):
    """Read only prices and sizes for the two assets. No receipt time backfill."""
    import pyarrow.compute as pc

    tokens = {}
    columns = "timestamp_received timestamp side price size best_bid best_ask event_type".split()
    for group in HOURS[hour][1]:
        ids = f.read_row_group(group, columns=["asset_id"])["asset_id"]
        for tok in pc.unique(ids).to_pylist():
            h = sha256(tok.encode()).hexdigest()
            if h in TOKEN_HASHES:
                tokens[tok] = TOKEN_HASHES.index(h)
        if not tokens:
            continue
        import pyarrow as pa

        locations = pc.indices_nonzero(pc.is_in(ids, value_set=pa.array(list(tokens))))
        records = f.read_row_group(group, columns=columns).take(locations)
        a = ids.take(locations).to_pylist()
        for i, r in enumerate(records.to_pylist()):
            if r["event_type"] == "last_trade_price":
                continue
            if r["event_type"] != "price_change":
                raise ValueError("unexpected event")
            rx, ts = [round((r[k] - START).total_seconds() * 1000) for k in columns[:2]]
            if rx < ts:
                raise ValueError("clock inversion")
            px, n, bid, ask = [
                int(r[k] * unit) for k, unit in zip(columns[3:7], (10000, 1000000, 10000, 10000))
            ]
            yield tokens[a[i]], rx, ts, r["side"], px, n, bid, ask


def side_at(ticks, cut):
    # Work backwards within the received prefix. Do not resolve same-time conflicts by row order.
    visible = [e for e in ticks if cut - 60000 <= e[1] <= e[0] < cut]
    if not visible:
        return None
    ts = max(e[1] for e in visible)
    quotes = {(e[5], e[6]) for e in visible if e[1] == ts}
    if len(quotes) != 1:
        return None
    bid, ask = quotes.pop()
    if not 0 < bid < ask < 10000:
        return None

    def lots(side, price):
        changes = sorted((t, q) for _, t, s, p, q, _, _ in visible if (s, p) == (side, price))
        if not changes:
            return None
        t, q = changes[-1]
        if q <= 0 or any(v != q for z, v in changes if z == t):
            return None
        if any(
            tt >= t and (b < price if side == "BUY" else a > price)
            for _, tt, _, _, _, b, a in visible
        ):
            return None
        return t, q

    return ts, bid, ask, lots("BUY", bid), lots("SELL", ask)


def evidence(ticks, second):
    cut = second * 1000
    y, n = [side_at(ticks[i], cut) for i in (0, 1)]
    if not y or not n or y[0] != n[0] or y[1] + n[2] != 10000 or y[2] + n[1] != 10000:
        return None

    # Five-share capacities, capped at one lot per decision across the whole study.
    def available(x, z):
        if x != z or x is None:
            return None
        return [min(47, x[1] // 5000000), cut - x[0]]

    if y[2] % 10 or n[2] % 10:
        raise ValueError("not on the mill grid")
    return [y[2] // 10, n[2] // 10, cut - y[0], available(y[4], n[3]), available(y[3], n[4])]


def market(folder):
    import pyarrow.parquet as pq

    for hour, (h, _) in HOURS.items():
        p = folder / f"polymarket_orderbook_2026-05-09T{hour:02}.parquet"
        if digest(p).hex() != h:
            raise ValueError("market source")
        yield from feed(pq.ParquetFile(p), hour)


def combine(tally_data, events):
    counts, named, batches, result = tally_data
    ticks = defaultdict(list)
    for i, *event in events:
        ticks[i].append(event)
    decisions = [row + [evidence(ticks, row[1]), evidence(ticks, row[1] + 1)] for row in counts]
    return dict(named=named, batches=batches, decisions=decisions, final_share=result)


def render(report):
    # One derived observation per line for a readable diff.
    fields = []
    for name, value in report.items():
        if isinstance(value, list):
            text = (
                "[\n" + ",\n".join("    " + json.dumps(x, allow_nan=False) for x in value) + "\n  ]"
            )
        else:
            text = json.dumps(value, allow_nan=False)
        fields.append("  " + json.dumps(name) + ": " + text)
    return "{\n" + ",\n".join(fields) + "\n}\n"


if __name__ == "__main__":
    src = Path(sys.argv[1])
    sys.stdout.write(render(combine(tally(src), market(src))))
