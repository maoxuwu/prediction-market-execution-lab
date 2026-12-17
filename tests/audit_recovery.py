"""Optional full raw pipeline with local synthetic Parquet, no archive downloads."""

import hashlib
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import duckdb

from research import rebuild_recovery as raw
from research import recovery, match_fees, rebuild_match_fees
from research.rebuild_repeat_fills import VENUES


def digest(path):
    return {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


class SyntheticRecovery(unittest.TestCase):
    def test_two_tokens_one_move_and_shared_second(self):
        with tempfile.TemporaryDirectory() as d, duckdb.connect(config={"threads": 1}) as db:
            root = Path(d)
            out = root / "saved"
            db.execute("""
                CREATE TABLE directory AS
                SELECT day::DATE end_date, CASE WHEN day='2026-11-03' THEN 'tx-5-house-election-winner'
                     ELSE 'texas-primary-winner' END event_slug,
                   'A'||day||i token1,'B'||day||i token2,0 closed,'[0.5,0.5]' outcome_prices,
                   DATE '2026-01-01' created_at,'Yes' answer1,'No' answer2,'ok' condition_id
                  FROM (VALUES ('2026-08-04',170),('2026-08-11',105),('2026-08-18',143),
                        ('2026-09-08',37),('2026-11-03',1056)) a(day,n),range(n) b(i)
            """)
            catalog = root / "markets.parquet"
            db.execute("COPY directory TO ? (FORMAT PARQUET)", [str(catalog)])
            spec = {"catalog": digest(catalog), "partitions": {}}
            db.execute("""CREATE TABLE stream(id VARCHAR,order_hash VARCHAR,maker_direction VARCHAR,
                taker VARCHAR,token_asset_id VARCHAR,timestamp BIGINT,token_amount DOUBLE,
                usdc_amount DOUBLE,fee_usdc DOUBLE,builder VARCHAR)""")
            for day in raw.DAYS:
                db.execute("DELETE FROM stream")
                t = (date.fromisoformat(day) - date(1970, 1, 1)).days * 86400 + 86400
                rows = []
                # At 910 a passive YES sale and a passive NO purchase both face a YES buyer.
                for i, (second, side, token, summary, qty, cost) in enumerate([
                        (400, "SELL", "A", False, 1, .52), (400, "BUY", "A", True, 1, .52),
                        (860, "BUY", "A", False, 1, .48), (860, "SELL", "A", True, 1, .48),
                        (910, "SELL", "A", False, 1, .51), (910, "BUY", "B", False, 2, .98),
                        (910, "BUY", "A", True, 3, 1.53), (910, "BUY", "A", False, 1, .49),
                        (910, "SELL", "A", True, 1, .49)]):
                    rows.append((f"137_{second}_{i}", f"{i:064x}", side, VENUES[0]
                                 if summary else "other", token + day + "0", t + second, qty, cost,
                                 .00123 if i == 7 else 0, f"0x{i % 2:064x}"))
                db.executemany("INSERT INTO stream VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
                path = root / f"{day}.parquet"
                db.execute("COPY stream TO ? (FORMAT PARQUET)", [str(path)])
                spec["partitions"][day] = dict(file=path.name, **digest(path))
            with patch.dict(raw.SOURCES, spec), patch.object(sys, "argv", ["rebuild", str(root), str(out)]):
                raw.main()
            found = recovery.load(out)
            self.assertEqual(len(found), 5)
            for x, seconds in found:
                self.assertEqual(x[9:], (3000000, 1530000, 1000000, 490000, 0))
                self.assertEqual(len(seconds), 1)
                self.assertEqual(recovery.classify(x, seconds), (1, 0))

            history = root / "history"
            args = ["rebuild", str(root), str(history), "--with-sides"]
            with patch.dict(raw.SOURCES, spec), patch.object(sys, "argv", args):
                raw.main()
            for name in ("moves.csv", "paired_seconds.csv"):
                self.assertEqual((out / name).read_bytes(), (history / name).read_bytes())
            self.assertFalse((out / "past_sides.csv").exists())
            for x, h, shared in recovery.with_history(found, history):
                self.assertEqual(h[2:], (1000000, 520000, 0, 0))
                self.assertTrue(shared)
                self.assertIsNone(recovery.weight_test(x, h))

            fees = root / "fee_check.csv"
            with patch.dict(raw.SOURCES, spec), patch.object(sys, "argv", ["fees", str(root), str(fees)]):
                rebuild_match_fees.main()
            rows = match_fees.load(fees)
            for day in raw.DAYS:
                self.assertEqual(rows[day, "maker", 1]["fee"], 1230)
                self.assertEqual(rows[day, "maker", 0]["fee"], 0)
                self.assertEqual(rows[day, "incoming", 0]["records"], 2)
                self.assertEqual(rows[day, "incoming", 1]["records"], 2)
