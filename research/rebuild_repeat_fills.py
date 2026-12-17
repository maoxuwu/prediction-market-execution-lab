"""Optional raw rebuild using local Parquet partitions and DuckDB 1.4.4. No network calls."""

import argparse
import csv
import hashlib
import io
import json
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).with_name("data")
SOURCES = json.loads((DATA / "repeat_sources.json").read_text(encoding="utf-8"))
DAYS = tuple(SOURCES["partitions"])
GENERAL = "2026-11-03"
# Public V2 exchange contracts. An incoming summary must not count as a second purchase.
VENUES = (
    "0xe111180000d2663c0091e4f400237545b87b996b",
    "0xe2222d279d744050d28e00520010520000310f59",
)
STATES = (
    "alabama alaska arizona arkansas california colorado connecticut delaware florida georgia "
    "hawaii idaho illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts "
    "michigan minnesota mississippi missouri montana nebraska nevada new-hampshire new-jersey "
    "new-mexico new-york north-carolina north-dakota ohio oklahoma oregon pennsylvania "
    "rhode-island south-carolina south-dakota tennessee texas utah vermont virginia washington "
    "west-virginia wisconsin wyoming"
)
POSTAL = (
    "al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh "
    "nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy"
)


def check_file(path, spec):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            digest.update(block)
    if path.stat().st_size != spec["bytes"] or digest.hexdigest() != spec["sha256"]:
        raise ValueError(f"Unexpected archive: {path.name}")


def catalog(db, path):
    check_file(path, SOURCES["catalog"])
    db.execute("SET TimeZone='UTC'")
    states = "(" + STATES.replace(" ", "|") + ")"
    postal = "(" + POSTAL.replace(" ", "|") + ")"
    db.execute(
        f"""
        CREATE TEMP TABLE markets AS
        WITH candidates AS (
            SELECT event_slug AS race, token1, token2, closed, try_cast(outcome_prices AS DOUBLE[]) AS y,
                   created_at,
                   CASE
                     WHEN end_date::DATE IN {DAYS[:-1]}
                          AND regexp_matches(event_slug, '-primary-winner(-[0-9]+)?$')
                       THEN end_date::DATE
                     WHEN end_date::DATE IN ('2026-11-03','2026-11-04') AND (
                         regexp_full_match(event_slug, '{postal}-(al|[0-9][0-9]?|at-large)-house-election-winner(-[0-9]+)?')
                      OR regexp_full_match(event_slug, '{states}-senate-election-winner(-[0-9]+)?')
                      OR regexp_full_match(event_slug, '{states}-governor-(election-winner|winner-2026|election-2026)(-[0-9]+)?')
                     ) THEN DATE '{GENERAL}'
                   END AS election
              FROM read_parquet(?)
             WHERE answer1='Yes' AND answer2='No' AND token1<>token2 AND condition_id IS NOT NULL
        )
        SELECT row_number() OVER (ORDER BY election,race,token1) AS market,
               election::VARCHAR AS day, race, token1, token2,
               CASE WHEN closed=1 AND y=[1,0] THEN 1 WHEN closed=1 AND y=[0,1] THEN 0 END AS pay_yes
          FROM candidates WHERE created_at<election
        """,
        [str(path)],
    )
    tokens(db)


def tokens(db):
    db.execute("""
        CREATE TEMP TABLE assets AS
        SELECT market, day, token1 AS asset, 1 AS yn FROM markets
        UNION ALL SELECT market, day, token2, 0 FROM markets
    """)
    n = db.sql("SELECT count(*), count(DISTINCT asset) FROM assets").fetchone()
    if n != (3022, 3022):
        raise ValueError(f"Contract universe changed: {n}")


def ingest(db, day, path):
    """Preserve both roles. Report the passive side once per match."""
    ingest_partition(db, day, path, SOURCES["partitions"][day])


def ingest_partition(db, day, path, expected):
    check_file(path, expected)
    origin = (date.fromisoformat(day) + timedelta(days=1) - date(1970, 1, 1)).days * 86400
    db.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE tape AS
        SELECT market, yn, timestamp-? AS t, lower(order_hash) AS id0,
               split_part(id,'_',2)::BIGINT AS block_no, split_part(id,'_',3)::INT AS log_no,
               maker_direction='BUY' AS buy, lower(taker) IN {VENUES} AS incoming,
               round(token_amount*1e6)::BIGINT AS q, round(usdc_amount*1e6)::BIGINT AS u,
               round(fee_usdc*1e6)::BIGINT AS fee,
               regexp_full_match(id,'137_[0-9]+_[0-9]+')
               AND regexp_full_match(lower(order_hash),'(0x)?[0-9a-f]{{64}}')
               AND maker_direction IN ('BUY','SELL') AS valid_id
          FROM read_parquet(?) JOIN assets ON token_asset_id=asset
         WHERE day=? AND timestamp>=? AND timestamp<?
        """,
        [origin, str(path), day, origin, origin + 18900],
    )
    check_tape(db)


def check_tape(db):
    n, unique, bad = db.sql("""
        SELECT count(*), count(DISTINCT (block_no, log_no)),
               countif((valid_id AND len(id0)>0 AND incoming IS NOT NULL
                        AND 0<u AND u<q AND fee>=0) IS NOT TRUE)
          FROM tape
    """).fetchone()
    conflicts = db.sql("""
        SELECT count(*) FROM (SELECT id0 FROM tape GROUP BY id0
        HAVING count(DISTINCT (market,yn,buy))<>1)
    """).fetchone()[0]
    if not n or n != unique or bad or conflicts:
        raise ValueError("Missing, duplicated or inconsistent archive records")


def aggregate(db):
    """One row per price cell, geography and pair of pre-decision indicators."""
    return db.sql("""
        WITH prints AS (
            SELECT market,t,sum(q) AS volume,sum(if(yn=1,u,q-u)) AS value_yes
              FROM tape WHERE NOT incoming GROUP BY market,t
        ), purchases AS (
            SELECT *,min(t) OVER (PARTITION BY id0) AS t0
              FROM tape WHERE buy AND NOT incoming
        ), orders AS (
            SELECT id0,market,yn,t0,
                   sum(q) FILTER(t=t0) AS first_q,sum(u) FILTER(t=t0) AS first_u,
                   countif(t>t0 AND t<t0+25)>0 AS repeated
              FROM purchases WHERE t0<17100 GROUP BY id0,market,yn,t0
        ), decisions AS (
            SELECT o.*,
               p.t>o.t0 AND
               50*(first_u*p.volume-first_q*if(o.yn=1,p.value_yes,p.volume-p.value_yes))
                 >=first_q*p.volume AS down
              FROM orders o ASOF JOIN prints p ON o.market=p.market AND o.t0+25>p.t
        ), totals AS (
            SELECT id0,
                   sum(if(t<=t0+40,q,0)) AS early,
                   sum(if(t>t0+40,q,0)) AS qty,
                   sum(if(t>t0+40,u,0)) AS cost,
                   sum(if(t>t0+40,fee,0)) AS charges
              FROM purchases WHERE t0<17100 AND t<=t0+900 GROUP BY id0
        )
        SELECT day,(day='2026-11-03' AND regexp_matches(race,'^(tx|texas)-'))::INT AS texas,
               first_u*100//first_q AS cent,repeated::INT AS repeated,down::INT AS down,
               count(*) AS orders,countif(qty>0) AS later,sum(qty) AS shares,sum(cost) AS principal,
               sum(if(qty=0,0,if(pay_yes IS NULL,error('Missing payment'),
                                 qty*if(yn=1,pay_yes,1-pay_yes)))) AS payout,
               sum(charges) AS fees,
               sum(least(qty,greatest(0,50000000-early))) AS remaining50
          FROM decisions JOIN totals USING(id0) JOIN markets USING(market)
         GROUP BY 1,2,3,4,5 ORDER BY 1,2,3,4,5
    """)


def write_day(db, day, path, writer, *, header):
    ingest(db, day, path)
    result = aggregate(db)
    if header:
        writer.writerow(result.columns)
    writer.writerows(result.fetchall())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Directory containing the six pinned Parquet files")
    parser.add_argument("output", type=Path, help="New CSV path")
    args = parser.parse_args()
    import duckdb

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    with duckdb.connect(config={"threads": 1, "autoinstall_known_extensions": False}) as db:
        catalog(db, args.directory / "markets.parquet")
        for n, day in enumerate(DAYS):
            file = SOURCES["partitions"][day]["file"]
            write_day(db, day, args.directory / file, writer, header=n == 0)
    with args.output.open("x", newline="", encoding="utf-8") as f:
        f.write(buffer.getvalue())


if __name__ == "__main__":
    main()
