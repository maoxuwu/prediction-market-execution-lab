"""Optional activity check with the two local directories and ten OrderFilled partitions."""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import quiet
from .rebuild_thin_bids import FILES, archive, directory


def occupancy(db, day):
    slots = defaultdict(list)
    for market, bucket in db.sql("""
        SELECT DISTINCT market, t//5 AS bucket
          FROM tape WHERE incoming AND q >= 1000000 AND t >= 0 AND t < 17100
         ORDER BY market, bucket
    """).fetchall():
        slots[market].append(bucket)
    markets = db.execute("SELECT market,race_no FROM roster WHERE day=?", [day]).fetchall()
    return Counter((race, tuple(slots[market])) for market, race in markets)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    root = cli.parse_args().folder
    import duckdb
    with duckdb.connect(config={"threads": 1}) as db:
        archive.catalog(db, root / "markets.parquet")
        directory(db, root / "markets_full.parquet")
        panel = list(quiet.panel())
        for day, files in FILES["partitions"].items():
            utc = date.fromisoformat(day) + timedelta(days=1)
            path = root / (utc.strftime("%Y_%m_%d") + ".parquet")
            archive.ingest_partition(db, day, path, files["tape"])
            expected = {(race, slots): n for d, race, n, slots in panel if d == day}
            if occupancy(db, day) != expected:
                raise ValueError(f"Series differ for {day}")
            print(day, sum(expected.values()), "markets verified")


if __name__ == "__main__":
    main()
