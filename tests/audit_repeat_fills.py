"""Optional DuckDB check of the raw reader, including the SQL timing boundaries."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb

from research import rebuild_repeat_fills as raw


class RawFills(unittest.TestCase):
    def test_cutoffs_mirror_and_sweeps(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as db:
            day = "2026-08-04"
            path = Path(tmp) / "orders.parquet"
            db.execute("""
                CREATE TABLE markets(market INT,day VARCHAR,race VARCHAR,pay_yes INT);
                INSERT INTO markets VALUES(1,'2026-08-04','mock',1);
                CREATE TABLE assets(market INT,day VARCHAR,asset VARCHAR,yn INT);
                INSERT INTO assets VALUES(1,'2026-08-04','A',1),(1,'2026-08-04','B',0);
                CREATE TABLE events(id VARCHAR,order_hash VARCHAR,maker_direction VARCHAR,
                    taker VARCHAR,token_asset_id VARCHAR,timestamp BIGINT,
                    token_amount DOUBLE,usdc_amount DOUBLE,fee_usdc DOUBLE)
            """)
            start = db.sql("SELECT epoch(DATE '2026-08-05')::BIGINT").fetchone()[0]
            # The first second buys 30. At +24 a 50c fill and a mirrored 46c
            # sell average 48c. An incoming summary would change this average.
            legs = [
                (0, 10), (0, 20), (24, 5), (40, 10), (41, 8), (900, 30), (901, 1),
            ]
            rows = [("a", "BUY", "other", "A", t, q, q / 2) for t, q in legs]
            rows.extend([
                ("b", "SELL", "other", "B", 24, 5, 2.7),
                ("c", "BUY", raw.VENUES[1], "A", 24, 100, 99),
                ("d", "SELL", "other", "A", 25, 10, 9),
                ("e", "BUY", "other", "A", 17100, 1, 0.5),
            ])
            db.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?)", [
                (f"137_{i}_{i}", h * 64, direction, who, asset, start + t, q, cost, 0)
                for i, (h, direction, who, asset, t, q, cost) in enumerate(rows)
            ])
            db.execute("COPY events TO ? (FORMAT PARQUET)", [str(path)])
            spec = dict(bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            with patch.dict(raw.SOURCES["partitions"], {day: spec}):
                raw.ingest(db, day, path)
                output = raw.aggregate(db)
                self.assertEqual(output.fetchall(), [
                    (day, 0, 50, 1, 1, 1, 1, 38_000_000, 19_000_000, 38_000_000, 0, 5_000_000)
                ])
                db.execute("INSERT INTO tape SELECT * FROM tape LIMIT 1")
                with self.assertRaises(ValueError):
                    raw.check_tape(db)
                with path.open("ab") as f:
                    f.write(b"changed")
                with self.assertRaises(ValueError):
                    raw.ingest(db, day, path)
