"""Optional bottom-up check against local Parquet files. See docs/thin-bids.md."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import rebuild_repeat_fills as archive
from . import thin_bids as study

UNIT = 1_000_000
FILES = json.loads(study.DATA.with_name("thin_sources.json").read_text(encoding="utf-8"))
DAYS = tuple(FILES["partitions"])
TIMES = range(900, 17100, 300)


def directory(db, path):
    """The second directory supplied the August tape. Keep only that intersection in August."""
    archive.check_file(path, FILES["markets"])
    db.execute("SET TimeZone='UTC'")
    db.execute(f"""
        CREATE TEMP TABLE roster AS
        WITH eligible AS (
            SELECT end_date::DATE::VARCHAR AS day, event_slug AS race, lower(condition_id) AS cond,
                   clob_token_ids[1] AS y, clob_token_ids[2] AS n
            FROM read_parquet(?)
            WHERE end_date::DATE IN {DAYS} AND created_at::TIMESTAMPTZ < end_date::DATE
              AND outcomes=['Yes','No'] AND len(clob_token_ids)=2 AND clob_token_ids[1]<>clob_token_ids[2]
              AND regexp_matches(event_slug,'-primary-winner(-[0-9]+)?$')
        )
        SELECT row_number() OVER (ORDER BY day,race,y) AS market,
               dense_rank() OVER (PARTITION BY day ORDER BY race) AS race_no, day, y, n, cond
        FROM eligible e WHERE day<>'2026-08-04' OR EXISTS (
            SELECT 1 FROM markets m WHERE m.day=e.day AND m.token1=e.y AND m.token2=e.n)
    """, [str(path)])
    db.execute("""
        CREATE OR REPLACE TEMP TABLE assets AS
        SELECT market, day, y AS asset, 1 AS yn, cond FROM roster
        UNION ALL SELECT market, day, n, 0, cond FROM roster
    """)
    if db.sql("SELECT count(*),count(DISTINCT asset) FROM assets").fetchone() != (5678, 5678):
        raise ValueError("Unexpected roster")


def units(x):
    v = float(x)*UNIT
    if abs(v-round(v)) > .0001:
        raise ValueError("Off grid")
    return round(v)


def quote(bids, asks, nb, na, bid, ask, mid, spread):
    """An invalid level anywhere makes the observation unusable."""
    if not nb or not na or bid is None or ask is None or bid >= ask:
        return None
    try:
        b, a = units(bid), units(ask)
        if units(mid*2) != b+a or units(spread) != a-b:
            return None
        sizes = []
        for raw, n, best, sign in ((bids, nb, b, -1), (asks, na, a, 1)):
            levels = [(units(p), units(q)) for p, q in json.loads(raw)]
            if len(levels) != n or levels[0][0] != best:
                return None
            if any(p <= 0 or p >= UNIT or q <= 0 for p, q in levels):
                return None
            if any(sign*(y[0]-x[0]) <= 0 for x, y in zip(levels, levels[1:])):
                return None
            sizes.append(levels[0][1])
        return b, a, *sizes
    except (ValueError, TypeError, OverflowError):
        return None


def quotes(db, day, path):
    midnight = (date.fromisoformat(day)-date(1970, 1, 1)).days*86400 + 86400
    cursor = db.execute("""
        SELECT market,yn,minute_ts+60-? AS t,lower(condition_id),cond,
               bids_json,asks_json,n_bid_levels,n_ask_levels,best_bid,best_ask,mid,spread
        FROM read_parquet(?) JOIN assets ON asset=asset_id
        WHERE day=? AND minute_ts BETWEEN ? AND ?
    """, [midnight, str(path), day, midnight + 840, midnight + 17040])
    result = {}
    while batch := cursor.fetchmany(1024):
        for k, y, t, first, second, *levels in batch:
            if t % 300 not in (0, 60):
                continue
            key = k, t, y
            if key in result or first.removeprefix("0x") != second.removeprefix("0x"):
                raise ValueError("Duplicate minute or inconsistent condition")
            result[key] = quote(*levels)
    return result


def pair(book, k, t):
    yes, no = (book.get((k, t, y)) for y in (1, 0))
    if yes and no and no == (UNIT-yes[1], UNIT-yes[0], yes[3], yes[2]):
        return no, yes


def groups(entries):
    """Reconcile passive legs to the next incoming summary for this block and question."""
    pending = defaultdict(list)
    windows = defaultdict(list)
    last = (-1, -1)
    for k, y, t, b, i, buy, incoming, q, u in entries:
        if (b, i) <= last:
            raise ValueError("Duplicated or out-of-order logs")
        last = b, i
        side = int(y == buy)
        if not incoming:
            pending[b, k].append((t, side, q, u if buy else q-u))
            continue
        legs = pending.pop((b, k), [])
        if not legs or any(time != t or s == side for time, s, _, _ in legs):
            raise ValueError("Unmatched summary")
        cash = u if not buy else q-u
        if sum(x[2] for x in legs) != q or abs(sum(x[3] for x in legs)-cash) > 1:
            raise ValueError("Unbalanced match")
        if 10 <= t % 300 < 60:
            windows[k, t-t%300, 1-side].append([(x[2], x[3]) for x in legs])
    if pending:
        raise ValueError("Unmatched legs")
    return windows


def volumes(matches, p):
    at = below = 0
    first = False
    for legs in matches:
        # Tolerance is one microdollar on the entire leg, inclusive.
        same = sum(q for q, u in legs if abs(q*p-u*UNIT) <= UNIT)
        low = sum(q for q, u in legs if q*p-u*UNIT > UNIT)
        if same and not at:
            first = bool(low)
        at += same
        below += low
    return at, below, at >= UNIT and first


def cases(markets, book, tape):
    for k in markets:
        for m in TIMES:
            start = pair(book, k, m)
            if not start:
                continue
            marks = [pair(book, k, m+dt) for dt in (60, 300)]
            for y, (price, _, qty, _) in enumerate(start):
                flow = volumes(tape.get((k, m, y), ()), price)
                yield (k, m, y), (qty, price, *(x[y][0] if x else None for x in marks), *flow)


def census(day, markets, panel):
    counts = defaultdict(Counter)
    for race in markets.values():
        counts[race]["contracts"] += 1
    for (k, m, y), a in panel.items():
        if y:
            continue
        b = panel[k, m, 1]
        r = counts[markets[k]]
        r["paired"] += 1
        if a[0] == b[0]:
            r["tied"] += 1
            continue
        both = min(a[4], b[4]) >= UNIT
        r["both"] += both
        for s, (_, p, b1, b5, at, low, lower) in zip(study.SIDES, sorted((a, b))):
            if at < UNIT:
                r[s+"_below_only"] += low >= UNIT
                continue
            r[s+"_at"] += 1
            r[s+"_lower"] += lower
            r[s+"_dual_lower"] += lower and both
            if b5 is not None:
                r[s+"_known"] += 1
                r[s+"_down"] += b5 < p
            label = "with" if lower else "without"
            if b1 is not None and b5 is not None:
                r[label+"_stayed"] += b1 < p and b5 < p
                r[label+"_recovered"] += b1 < p <= b5
                r[label+"_new"] += b5 < p <= b1
            for t, x, z in [(1, p, b1), (5, p, b5), (15, b1, b5)]:
                if x is not None and z is not None:
                    r[f"{label}_seen{t}"] += 1
                    r[f"{label}_down{t}"] += z < x
    return {(day, j): r for j, r in counts.items()}


def generate(db, day, book):
    markets = dict(db.execute("SELECT market,race_no FROM roster WHERE day=?", [day]).fetchall())
    records = db.sql("""
        SELECT market,yn,t,block_no,log_no,buy,incoming,q,u FROM tape ORDER BY block_no,log_no
    """).fetchall()
    panel = dict(cases(markets, book, groups(records)))
    return census(day, markets, panel), panel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    root = parser.parse_args().folder
    import duckdb
    with duckdb.connect(config={"threads": 1}) as db:
        archive.catalog(db, root / "markets.parquet")
        directory(db, root / "markets_full.parquet")
        expected = study.read()
        for day, files in FILES["partitions"].items():
            utc = (date.fromisoformat(day)+timedelta(days=1)).isoformat()
            path = root / f"date={utc}" / "data_0.parquet"
            archive.check_file(path, files["book"])
            archive.ingest_partition(db, day, root / (utc.replace("-", "_")+".parquet"), files["tape"])
            result, _ = generate(db, day, quotes(db, day, path))
            if result != {k: v for k, v in expected.items() if k[0] == day}:
                raise ValueError(f"Counts changed on {day}")
            print(day, len(result), "race rows verified")


if __name__ == "__main__":
    main()
