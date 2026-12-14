"""Optional DuckDB integration checks. Entirely synthetic, no settlement columns."""

from pathlib import Path
import tempfile
import unittest

import duckdb

from research.archive import read_file


class ParquetSelection(unittest.TestCase):
    def test_select_latest_then_validate_even_if_an_older_row_is_clean(self):
        with tempfile.TemporaryDirectory() as folder, duckdb.connect(":memory:") as db:
            path = str(Path(folder) / "books.parquet")
            # At 10s the latest Up is locked. At 13s two Up stamps tie.
            # Down starts late. The rows are deliberately unordered.
            db.execute("""
                CREATE TABLE books AS
                SELECT 'a' AS market_slug, 'btc' AS coin, '5m' AS contract_length,
                       to_timestamp(130) AS market_end_at, outcome, outcome AS token_id,
                       to_timestamp(stamp) AS captured_at, [bid] AS bid_prices, [1.] AS bid_sizes,
                       [0.5] AS ask_prices, [2.5] AS ask_sizes, bid AS best_bid,
                       0.5 AS best_ask, bid >= 0.5 AS crossed
                FROM (VALUES ('Up', 13, 0.4), ('Down', 11, 0.4), ('Up', 9, 0.4),
                             ('Up', 13, 0.3), ('Up', 10, 0.5), ('Up', 14, 0.4))
                AS tmp(outcome, stamp, bid)
            """)
            db.table("books").write_parquet(path)
            a = read_file(db, path, "5m", [120, 117])["a"]
            self.assertEqual(a.at("Up", 120, 2).status, "crossed")
            self.assertEqual(a.at("Up", 117, 2).status, "duplicate")
            self.assertEqual(a.at("Down", 120, 2).status, "no_prior")
            self.assertEqual(a.at("Down", 117, 2).status, "ok")
            self.assertEqual(a.at("Down", 117, 1).status, "stale")
            db.execute("UPDATE books SET token_id = 'Up' WHERE outcome = 'Down'")
            other = str(Path(folder) / "reused.parquet")
            db.table("books").write_parquet(other)
            with self.assertRaisesRegex(ValueError, "reused token"):
                read_file(db, other, "5m", [120])


if __name__ == "__main__":
    unittest.main()
