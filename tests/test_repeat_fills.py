"""Accounting checks on compact cells, independent of the raw archive reader."""

import csv
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from research.repeat_fills import Cell, cells, compare, pct


class RepeatPurchases(unittest.TestCase):
    def test_a_large_win_can_reverse_the_count_result(self):
        # All three orders started at 50 cents. The flagged order buys 10
        # more microshares and wins. Another buys 2 and loses. The third stops.
        rows = [
            Cell("2026-08-04", 0, 50, 1, 0, 1, 1, 10, 5, 10, 1, 4),
            Cell("2026-08-04", 0, 50, 0, 0, 2, 1, 2, 1, 0, 0, 2),
        ]
        x = compare(rows)
        self.assertEqual(x["flagged_later"], 1)
        self.assertEqual(x["matched_later"], Fraction(2, 3))
        self.assertEqual(x["saved"], -5)
        self.assertEqual(x["with_fees"], -4)
        self.assertEqual(x["random"], Fraction(-4, 3))
        self.assertEqual(x["volume_term"], -2)
        self.assertEqual(x["same_quantity"], Fraction(-5, 3))

    def test_empty_volume_and_no_overlap(self):
        rows = [
            Cell("2026-08-04", 0, 40, 0, 1, 7, 0, 0, 0, 0, 0, 0),
            Cell("2026-08-04", 0, 50, 1, 0, 4, 1, 10, 5, 0, 0, 6),
            Cell("2026-08-11", 0, 50, 0, 0, 4, 1, 10, 5, 10, 0, 0),
        ]
        self.assertEqual(compare(rows, "down")["matched_later"], 0)
        self.assertEqual(compare(rows)["random"], 5)
        self.assertEqual(compare(rows)["same_quantity"], 0)
        self.assertEqual(pct(0, 0), "n/a")
        with self.assertRaises(ValueError):
            compare([])

    def test_duplicate_cells_and_impossible_payouts(self):
        row = Cell("2026-08-04", 0, 40, 1, 0, 3, 2, 45, 18, 20, 0, 10)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "table.csv"
            for data in ([row, row], [row._replace(payout=46)], [row._replace(later=0)]):
                with path.open("w", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerows([Cell._fields, *data])
                with self.assertRaises(ValueError):
                    list(cells(path))

    def test_totals_and_texas_sensitivity(self):
        data = list(cells())
        r = compare(data)
        self.assertEqual((r["orders"], r["later"]), (107264, 3069))
        self.assertEqual((r["alerts"], r["flagged_later"]), (7495, 871))
        self.assertEqual(r["saved"], -46034008649)
        self.assertEqual(r["saved"], r["cost"] - r["payout"])
        self.assertEqual(r["saved"], r["random"] + r["volume_term"] + r["same_quantity"])
        self.assertGreater(compare([c for c in data if not c.texas])["saved"], 0)
        fall = compare(data, "down")
        self.assertEqual((fall["alerts"], fall["flagged_later"]), (7775, 0))
