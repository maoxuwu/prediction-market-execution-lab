"""Rebuild the Italy teaching case from pinned files, offline. Requires PyArrow."""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal as D
from math import fsum
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

SOURCE = Path(__file__).with_name("data") / "italy_sources.json"
DAY = datetime.fromisoformat("2026-03-23T00:00:00+00:00")
BLOCK = DAY.replace(hour=15, minute=57, second=31)


def require(test, reason):
    if not test:
        raise ValueError(reason)


def checked(stream, expected):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(2**20), b""):
        h.update(chunk)
    require(h.hexdigest() == expected, "different source version")
    stream.seek(0)
    return stream


def matching_rows(table, field, values, columns):
    """Read selected columns for row groups with matching public identifiers."""
    source = pq.ParquetFile(table)
    for i in range(source.num_row_groups):
        col = source.read_row_group(i, columns=[field], use_threads=False).column(0)
        ids = pc.indices_nonzero(pc.is_in(col, value_set=pa.array(values, type=col.type)))
        if len(ids):
            rows = source.read_row_group(i, columns=columns, use_threads=False).take(ids)
            yield from rows.to_pylist()


def instruments(table, spec):
    cols = ["description", "condition_id", "outcomes", "clob_token_ids", "order_min_size"]
    (row,) = matching_rows(table, "market_id", [spec["market_id"]], cols)
    require(
        hashlib.sha256(row["description"].encode()).hexdigest() == spec["market_terms_sha256"],
        "terms",
    )
    require(row["outcomes"] == ["Yes", "No"] and row["order_min_size"] == 5, "instrument")
    yes, no = row["clob_token_ids"]
    require(yes != no, "duplicate assets")
    return "0x" + row["condition_id"], {yes: "YES", no: "NO"}


def releases(root, history):
    weights = {}
    overseas = None
    reports = []
    for src in history:
        path = root / src["commit"] / src["name"]
        with path.open("rb") as f:
            rows = list(
                csv.DictReader(io.TextIOWrapper(checked(f, src["sha256"]), encoding="utf-8-sig"))
            )
        if src["name"] == "affluenza.csv":
            for r in rows:
                if r["livello"] == "regione" and r["rilevazione"] == "4":
                    voters, eligible = int(r["votanti_t"]), int(r["elettori_t"])
                    stations, seen = int(r["sezioni_tot"]), int(r["sezioni_perv"])
                    weights[r["cod_reg"]] = min(eligible, voters * stations / seen * 0.99)
            require(len(weights) == 20, "turnout coverage")
            continue
        counts = defaultdict(Counter)
        for r in rows:
            require(r["quesito_cod"] == "1", "wrong question")
            y, n = int(r["voti_si"]), int(r["voti_no"])
            if r["area"] == "estero":
                require(r["livello"] == "nazionale", "overseas layer")
                overseas = y, n, int(r["elettori_t"])
            else:
                require(
                    r["area"] == "italia" and r["livello"] in ("comune", "provincia"),
                    "domestic layer",
                )
                counts[r["cod_reg"]].update(yes=y, valid=y + n)
        require(counts.keys() == weights.keys() and overseas is not None, "incomplete edition")
        y, n, cap = overseas
        overseas_left = max(0, 0.30 * cap - y - n)
        yes = sum(d["yes"] for d in counts.values())
        valid = sum(d["valid"] for d in counts.values())
        anchor = yes / valid
        left = {k: max(0, weights[k] - d["valid"]) for k, d in counts.items()}
        outstanding = fsum(left.values()) + overseas_left
        extra = overseas_left * (y + 50000) / (y + n + 100000)
        pooled = fsum(left.values()) * anchor + extra
        regional = (
            fsum(
                left[k] * (d["yes"] + 100000 * anchor) / (d["valid"] + 100000)
                for k, d in counts.items()
            )
            + extra
        )
        need = 0.5 - (2 * yes - valid + y - n) / (2 * outstanding)
        reports.append(
            dict(
                push=src["push"],
                needed=round(need, 12),
                regional=round(regional / outstanding, 12),
                simple=round(pooled / outstanding, 12),
            )
        )
    return reports


def transactions(table, tokens):
    """Taker rows count the economic legs once. The extra aggregate is a check only."""
    cols = [
        "asset_id",
        "block_timestamp",
        "tx_hash",
        "log_index",
        "wallet_role",
        "size",
        "price",
        "operation_type",
        "event_type",
        "intent_adjusted",
    ]
    groups = defaultdict(dict)
    for x in matching_rows(table, "asset_id", list(tokens), cols):
        moment = x["block_timestamp"]
        if moment.tzinfo is None:  # The pinned provider specifies UTC throughout.
            moment = moment.replace(tzinfo=DAY.tzinfo)
        if x["event_type"] != "trade" or moment != BLOCK:
            continue
        require(not x["intent_adjusted"], "unexpected adjustment")
        item = groups[x["tx_hash"], x["log_index"]]
        role = x["wallet_role"]
        require(role not in item, "duplicate side")
        item[role] = x

    require(len({tx for tx, _ in groups}) == 1, "ambiguous time selection")
    orders = [groups[k] for k in sorted(groups)]
    total = orders.pop()
    require(set(total) == {"maker"}, "expected one terminal aggregate")
    row = total["maker"]
    require(tokens[row["asset_id"]] == "YES" and row["operation_type"] == "buy", "aggregate side")
    direct, complement = Counter(), Counter()
    tail = 0
    for pair in orders:
        require(set(pair) == {"maker", "taker"}, "unpaired log")
        a, b = pair["taker"], pair["maker"]
        require(all(a[k] == b[k] for k in ("asset_id", "size", "price")), "leg mismatch")
        no = tokens[a["asset_id"]] == "NO"
        expected = ("sell", "buy") if no else ("buy", "sell")
        require((a["operation_type"], b["operation_type"]) == expected, "mixed directions")
        px = D(str(a["price"])) * 1000
        tick = round(px)
        require(abs(px - tick) < D(".0001"), "cannot normalize to a mill")
        no_price = tick if no else 1000 - tick
        size = D(str(a["size"]))
        (direct if no else complement)[no_price] += size
        tail += no_price < 980
    shares = direct + complement
    cash = sum((1000 - p) * q for p, q in shares.items()) / 1000
    require(sum(shares.values()) == D(str(row["size"])), "size mismatch")
    require(abs(cash - D(str(row["size"])) * D(str(row["price"]))) < D(".000002"), "cash mismatch")
    return direct, complement, len(orders), tail


def tick(p):
    price = D(str(p)) * 1000
    require(price == int(price) and 0 < price < 1000, "price off grid")
    return int(price)


def book_image(e):
    return tuple({tick(p): D(str(q)) for p, q in e[k]} for k in ("bids", "asks"))


def revise(state, e):
    part = state[{"BUY": 0, "SELL": 1}[e["change_side"]]]
    p, q = tick(e["change_price"]), D(str(e["change_size"]))
    if q:
        part[p] = q
    else:
        part.pop(p, None)


def point(rows, cut):
    """A short independent replay for the four selected prefixes. Fail on a conflict."""
    prefix = [x for x in rows if x[0] < cut]
    start = max(i for i, (_, _, e) in enumerate(prefix) if e["update_type"] == "book_snapshot")
    require(
        cut - prefix[start][0] <= timedelta(seconds=120)
        and cut - prefix[-1][0] <= timedelta(seconds=30),
        "stale",
    )
    state = book_image(prefix[start][2])
    latest = {}
    for t, _, e in prefix[start + 1 :]:
        key = (t, e["change_side"], tick(e["change_price"]))
        value = D(str(e["change_size"]))
        require(latest.setdefault(key, value) == value, "ambiguous level")
        revise(state, e)
        require(
            (max(state[0]), min(state[1])) == (tick(e["best_bid"]), tick(e["best_ask"])),
            "top mismatch",
        )
    bid, ask = max(state[0]), min(state[1])
    require(bid < ask, "crossed")
    return bid, ask


def observation(table, condition, tokens, reports):
    cols = ["timestamp_received", "timestamp_created_at", "data"]
    both = defaultdict(list)
    for x in matching_rows(table, "market_id", [condition], cols):
        r, c = x["timestamp_received"], x["timestamp_created_at"]
        require(r < c, "revisit the clock caveat")
        e = json.loads(x["data"])
        require(e["market_id"] == condition and tokens[e["token_id"]] == e["side"], "side")
        both[e["side"]].append((c, r, e))

    for side in both:
        both[side].sort(key=lambda item: item[:2])
    for report in reports[1:]:
        push = datetime.fromisoformat(report["push"].replace("Z", "+00:00"))
        decision = push + timedelta(seconds=60)
        for k in (-1, 1):
            cut = decision + timedelta(seconds=k)
            bid, ask = point(both["NO"], cut)
            ybid, yask = point(both["YES"], cut)
            require((ybid, yask) == (1000 - ask, 1000 - bid), "not complementary")
            if k == -1:
                report.update(no_bid=bid, yes_mid_mills=(ybid + yask) / 2)
            else:
                report.update(arrival_no_ask=ask)
    return both


def drop(rows, side):
    """Identify the largest loss of displayed depth between consecutive images near the block."""
    images = [
        j
        for j, (t, _, e) in enumerate(rows)
        if abs(t - BLOCK) < timedelta(seconds=120) and e["update_type"] == "book_snapshot"
    ]

    def levels(state):
        if side == "NO":
            return state[0].copy()
        return {1000 - p: q for p, q in state[1].items()}

    def loss(pair):
        a, b = (levels(book_image(rows[i][2])) for i in pair)
        return sum(max(D(0), q - b.get(p, 0)) for p, q in a.items())

    i, j = max(zip(images, images[1:]), key=loss)
    state = book_image(rows[i][2])
    before = None
    for t, _, e in rows[i + 1 : j]:
        if t == rows[j][0] and before is None:
            before = levels(state)
        revise(state, e)
    require(before and state == book_image(rows[j][2]), "snapshot replay")
    return before, levels(state), rows[j][0]


def build(root, streams):
    spec = json.loads(SOURCE.read_text(encoding="utf8"))
    reports = releases(root, spec["ondata"])

    def source(name):
        return checked(streams[name], spec["parquet"][name])

    condition, tokens = instruments(source("markets_full.parquet"), spec)
    a, b, legs, tail = transactions(source("day_2026-03-23.parquet"), tokens)
    both = observation(
        source("polymarket_orderbook_2026-03-23T15.parquet"), condition, tokens, reports
    )
    before, after, t = drop(both["NO"], "NO")
    require((before, after, t) == drop(both["YES"], "YES"), "complement mismatch")
    ladder = []
    for p in sorted(a + b, reverse=True):
        removed = before[p] - after.get(p, 0)
        require(abs(a[p] + b[p] - removed) < D(".005"), "price-level reconciliation")
        ladder.append([p, str(a[p]), str(b[p]), str(removed)])
    require(
        {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)} == set(a + b),
        "extra change",
    )
    return dict(
        releases=reports,
        block=BLOCK.isoformat(),
        book_group=t.isoformat(),
        reversed_rows=sum(map(len, both.values())),
        legs=legs,
        tail_legs=tail,
        residual=str(after[min(a + b)]),
        levels=ladder,
    )


def main():
    from contextlib import ExitStack

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    args = parser.parse_args()
    names = json.loads(SOURCE.read_text(encoding="utf8"))["parquet"]
    with ExitStack() as stack:
        handles = {n: stack.enter_context((args.inputs / n).open("rb")) for n in names}
        result = build(args.inputs, handles)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
