"""Integer fee arithmetic, role splits and the held inventory example."""

from collections import Counter
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from research import match_fees as audit
from research.rebuild_match_fees import compare


class FeeBasis(unittest.TestCase):
    def test_dispersion_and_complements(self):
        # 25 shares at 20 cents and another 25 at 80 cents.
        q = 25_000_000
        x, y = 5_000_000, 20_000_000
        self.assertEqual(audit.fee(q, x), audit.fee(q, y))
        self.assertEqual(audit.fee(2*q, x+y), 500_000)
        self.assertEqual(audit.fee(q, x) + audit.fee(q, y), 320_000)
        row = Counter()
        compare(row, 2*q, x+y, 500_000, [(q, x), (q, y)])
        self.assertEqual(row["additional"], 180_000)
        self.assertEqual((row["disputed"], row["closer_mean"], row["exact"]), (1, 1, 1))
        self.assertEqual(row["exact_levels"], 0)

    def test_round_once_and_keep_an_exact_boundary(self):
        self.assertEqual(audit.truncate(Fraction(2999, 100)), 20)
        self.assertEqual(audit.truncate(Fraction(30)), 30)
        self.assertEqual(audit.truncate(audit.fee(1000, 500)), 10)
        self.assertEqual(audit.truncate(audit.fee(500, 250)), 0)

    def test_amount_tolerance_cannot_enter_price_comparison(self):
        row = Counter()
        legs = [(100_000, 20_000), (100_000, 80_000)]
        compare(row, 200_000, 99_999, 2_000, legs)
        self.assertEqual((row["off_by_one"], row["disputed"]), (1, 0))
        with self.assertRaises(ValueError):
            compare(row, 200_000, 99_998, 2_000, legs)
        with self.assertRaises(ValueError):
            compare(row, 199_999, 100_000, 2_000, legs)
        for q, u in [(0, 0), (1, 1), (100, -1), (20, 20.5), (True, 1)]:
            with self.assertRaises(ValueError):
                audit.fee(q, u)

    def test_same_price_split_cannot_distinguish_bases(self):
        row = Counter()
        compare(row, 1000, 500, 10, [(500, 250), (500, 250)])
        self.assertEqual((row["exact_levels"], row["disputed"], row["additional"]), (1, 0, 0))

    def test_offline_counts_and_builder_partition(self):
        rows = audit.load()
        incoming = [v for (_, side, _), v in rows.items() if side == "incoming"]
        self.assertEqual(sum(v["records"] for v in incoming), 105_945)
        self.assertEqual(sum(v["exact"] for v in incoming), 103_427)
        self.assertEqual(sum(v["disputed"] for v in incoming), 5_356)
        self.assertTrue(all(v["disputed"] == v["closer_mean"] for v in incoming))
        self.assertEqual(sum(v["records"] for v in rows.values()), 300_977)
        self.assertTrue(all(v["above"] == 0 for (_, _, tagged), v in rows.items() if not tagged))

    def test_bad_counts_and_missing_groups(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "tiny.csv"
            lines = (audit.DATA / "match_fees.csv").read_text().splitlines()
            for table in [lines[:-1], lines + lines[1:2], [lines[0], "bad"], lines[:1] +
                          [lines[1].replace(",3600,", ",0,", 1)] + lines[2:]]:
                f.write_text("\n".join(table))
                with self.assertRaises(ValueError):
                    audit.load(f)

    def test_hold_limits_fixed(self):
        paths = audit.exits.load()
        n, old, new, gap = audit.sensitivity(paths, 250)
        self.assertEqual(n, 52)
        self.assertAlmostEqual(old, 1.0823808246)
        self.assertAlmostEqual(new, 1.0801734615)
        self.assertLess(gap, .05)
        self.assertAlmostEqual(audit.repriced(((200, 2500), (800, 2500)), True), 49)
