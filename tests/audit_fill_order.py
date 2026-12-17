"""Optional raw-reader test. Run with DuckDB 1.4.4 in an offline environment."""
import hashlib
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import duckdb

from research import rebuild_fill_order as raw
from research.fill_order import summarize


def spec(path):
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)


class Rebuild(unittest.TestCase):
    def test_filter_boundaries_complements_and_file_validation(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect(config={"threads": 1}) as db:
            catalog = Path(tmp) / "catalog.parquet"
            tape = Path(tmp) / "tape.parquet"
            db.execute("""
                CREATE TABLE markets(event_slug VARCHAR, clob_token_ids VARCHAR[], end_date DATE,
                                     created_at DATE, outcomes VARCHAR[])
            """)
            rows = [
                ("x-mayoral-election-winner", "05-07"),
                ("colombia-presidential-election", "06-21"),
                ("az-01-democratic-primary-winner", "07-21"),
                ("bahia-governor-election-winner", "10-04"),
                ("texas-senate-election-winner", "11-03"),
                ("not-an-election", "07-21"),
            ]
            db.executemany("INSERT INTO markets VALUES (?,?,?,?::DATE,['Yes','No'])", [
                (race, [f"yes{i}", f"no{i}"], "2026-" + end, "2026-04-01")
                for i, (race, end) in enumerate(rows)
            ])
            db.execute("""INSERT INTO markets VALUES
                ('colombia-presidential-election',['new1','new2'],'2026-06-21','2026-06-21',['Yes','No'])""")
            db.execute("COPY markets TO ? (FORMAT PARQUET)", [str(catalog)])
            with patch.dict(raw.SOURCES, {"catalog": spec(catalog)}):
                raw.catalog(db, catalog)
            self.assertEqual(db.sql("SELECT count(*) FROM assets").fetchone(), (10,))
            day = "2026-07-22"
            epoch = (date.fromisoformat(day) - date(1970, 1, 1)).days * 86400
            db.execute("""
                CREATE TABLE events(id VARCHAR, timestamp BIGINT, token_asset_id VARCHAR,
                    maker_direction VARCHAR, taker_direction VARCHAR, taker VARCHAR,
                    order_hash VARCHAR, token_amount DOUBLE, usdc_amount DOUBLE)
            """)
            v = raw.VENUES[0]
            legs = [
                (1, 0, "yes2", "BUY", "maker", "a", 1, 0.6),
                (2, 0, "yes2", "BUY", "maker", "b", 3, 1.8),
                (3, 0, "no2", "BUY", v, "c", 4, 1.6),
                (4, 11, "yes2", "BUY", "maker", "b", 2, 1.2),
                (5, 11, "yes2", "SELL", v, "d", 2, 1.2),
                (6, 86400, "yes2", "BUY", "maker", "e", 1, 0.6),
                (7, 11, "yes4", "BUY", "maker", "f", 1, 0.2),
            ]
            db.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?)", [
                (f"137_{100+t}_{i}", epoch+t, token, side, "BUY" if side == "SELL" else "SELL",
                 who, order * 64, qty, amount)
                for i, t, token, side, who, order, qty, amount in reversed(legs)
            ])
            db.execute("COPY events TO ? (FORMAT PARQUET)", [str(tape)])
            with patch.dict(raw.SOURCES["partitions"], {day: spec(tape)}):
                result = raw.read_day(db, day, tape)
                self.assertEqual([l.summary for l in result], [3, 3, 5])
                r = summarize(day, result)[0]
                self.assertEqual((r.orders, r.paired_groups, r.paired_last_11_900), (2, 1, 1))
                with tape.open("ab") as f:
                    f.write(b"changed")
                with self.assertRaises(ValueError):
                    raw.read_day(db, day, tape)
