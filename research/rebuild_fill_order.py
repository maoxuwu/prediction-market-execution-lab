"""Optional rebuild from a local catalog and five pinned OrderFilled partitions."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from .fill_order import Counts, Leg, summarize
from .rebuild_repeat_fills import DATA, POSTAL, STATES, VENUES, check_file

SOURCES = json.loads((DATA / "fill_order_sources.json").read_text(encoding="utf-8"))


def catalog(db, path):
    check_file(path, SOURCES["catalog"])
    db.execute("SET TimeZone='UTC'")
    states = "(" + STATES.replace(" ", "|") + ")"
    postal = "(" + POSTAL.replace(" ", "|") + ")"
    db.execute(f"""
        CREATE TEMP TABLE assets AS
        WITH indexed AS (
            SELECT event_slug AS race, clob_token_ids AS tokens, end_date::DATE AS ends,
                   created_at::TIMESTAMPTZ AS born
              FROM read_parquet(?)
             WHERE outcomes=['Yes','No'] AND len(clob_token_ids)=2
               AND clob_token_ids[1]<>clob_token_ids[2]
        ), days AS (
            SELECT *, CASE
              WHEN ends='2026-05-07' AND ends_with(race,'-mayoral-election-winner') THEN '2026-05-07'
              WHEN ends='2026-06-21' AND race='colombia-presidential-election' THEN '2026-06-21'
              WHEN ends='2026-07-21' AND regexp_matches(race,'^(arizona|az)-.*-primary-winner(-[0-9]+)?$')
                THEN '2026-07-22'
              WHEN ends='2026-10-04' AND (contains(race,'brazil') OR regexp_matches(race,
                '^(bahia|cear|goias|minas-gerais|pernambuco|rio-grande-do-sul|santa-catarina|so-paulo)-governor-election-winner(-[0-9]+)?$'))
                THEN '2026-10-04'
              WHEN ends IN ('2026-11-03','2026-11-04') AND (
                  regexp_full_match(race,'{postal}-(al|[0-9][0-9]?|at-large)-house-election-winner(-[0-9]+)?')
                  OR regexp_full_match(race,'{states}-senate-election-winner(-[0-9]+)?')
                  OR regexp_full_match(race,'{states}-governor-(election-winner|winner-2026|election-2026)(-[0-9]+)?')
              ) THEN '2026-10-28' END AS day
              FROM indexed
        )
        SELECT day, tokens[1] AS market, unnest(tokens) AS asset
          FROM days WHERE born < day::DATE
        """, [str(path)])
    if not db.sql("SELECT count(DISTINCT day)=5 AND count(*)=count(DISTINCT asset) FROM assets").fetchone()[0]:
        raise ValueError("Missing dates or ambiguous token mapping")


def passive(rows):
    """Close a match when its incoming summary appears. Reconcile both tokens."""
    pending = defaultdict(list)
    previous = None
    for t, b, i, market, token, side, key, q, cash, incoming, valid in rows:
        if not valid or not (0 < cash < q and 0 <= t < 86400 and key and token
                             and side in ("buy", "sell") and incoming in (True, False)):
            raise ValueError("Invalid fill")
        if previous is not None and (b, i) <= previous:
            raise ValueError("Unordered or duplicate logs")
        previous = b, i
        if not incoming:
            pending[market, b].append((t, i, token, side, key, q, cash))
            continue
        legs = pending.pop((market, b), [])
        principal = 0
        shares = 0
        for second, index, asset, action, order, size, cost in legs:
            if second != t or order == key or (asset == token) != (action != side):
                raise ValueError("Inconsistent maker and incoming order")
            shares += size
            principal += cost if asset == token else size - cost
        if shares != q or abs(principal - cash) > 1:
            raise ValueError("Match does not reconcile")
        for second, index, asset, action, order, size, cost in legs:
            yield Leg(second, b, index, i, asset, action, order, size, cost)
    if pending:
        raise ValueError("Missing incoming summary")


def read_day(db, day, path):
    check_file(path, SOURCES["partitions"][day])
    origin = (date.fromisoformat(day) - date(1970, 1, 1)).days * 86400
    rows = db.execute(f"""
        SELECT timestamp-?, split_part(id,'_',2)::BIGINT AS b, split_part(id,'_',3)::INT AS i,
               market, asset, lower(maker_direction), lower(order_hash),
               round(token_amount*1e6)::BIGINT, round(usdc_amount*1e6)::BIGINT,
               lower(taker) IN {VENUES},
               regexp_full_match(id,'137_[0-9]+_[0-9]+') AND taker IS NOT NULL
               AND regexp_full_match(lower(order_hash),'(0x)?[0-9a-f]{{64}}')
               AND maker_direction IN ('BUY','SELL') AND taker_direction IN ('BUY','SELL')
               AND maker_direction<>taker_direction
               AND abs(token_amount*1e6-round(token_amount*1e6)) < 0.01
               AND abs(usdc_amount*1e6-round(usdc_amount*1e6)) < 0.01
          FROM read_parquet(?) JOIN assets ON token_asset_id=asset
         WHERE day=? AND timestamp>=? AND timestamp<? ORDER BY b,i
        """, [origin, str(path), day, origin, origin + 86400]).fetchall()
    return list(passive(rows))


def write_table(rows, file):
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(Counts._fields)
    writer.writerows(rows)


def main():
    import duckdb
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    with duckdb.connect(config={"threads": 1, "autoinstall_known_extensions": False}) as db:
        catalog(db, args.folder / "markets_full.parquet")
        for day, spec in SOURCES["partitions"].items():
            legs = read_day(db, day, args.folder / spec["file"])
            for grouping in ("match", "second"):
                rows.extend(summarize(day, legs, grouping))
    with args.output.open("x", newline="", encoding="utf-8") as f:
        write_table(rows, f)


if __name__ == "__main__":
    main()
