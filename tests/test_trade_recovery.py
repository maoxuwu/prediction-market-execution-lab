import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from research.rebuild_recovery import measure, write
from research.recovery import Decision, Second, classify, load, report

DAY = "2026-11-03"


class Measurement(unittest.TestCase):
    def test_strict_clock_and_exact_half(self):
        # For 00:15:00, history stops at second 890. The mark is [900,1200).
        tape = [(289, True, 1000, 800), (290, True, 100, 40),
                (830, False, 100, 38), (890, False, 500, 100),
                (899, False, 500, 200), (900, True, 100, 39),
                (1199, False, 100, 39), (1200, False, 100, 1)]
        x, common = next(measure(tape, DAY, 495, 1))
        self.assertEqual((x.start, x.yes, x.line), (900, 1, Fraction(39, 100)))
        self.assertEqual(classify(x), (1, 1))
        self.assertEqual(x.sell_at_line_or_higher_q, 100)
        self.assertEqual(common, [])

    def test_rising_yes_means_falling_no(self):
        tape = [(400, True, 100, 60), (870, True, 100, 65),
                (901, False, 100, 62), (901, True, 200, 128)]
        x, common = next(measure(tape, DAY, 495, 1))
        self.assertEqual(x.yes, 0)
        self.assertEqual(x[5:13], (100, 40, 100, 35, 100, 38, 200, 72))
        self.assertEqual(classify(x, common), (1, 0))

    def test_same_second_uses_equal_time_weights(self):
        x = Decision(DAY, 1, 495, 900, 1, 100, 52, 100, 48, 10100, 4060, 10100, 5940, 10000)
        shared = [Second(495, 902, 10000, 4000, 100, 40), Second(495, 950, 100, 60, 10000, 5900)]
        self.assertEqual(classify(x), (0, 1))
        self.assertEqual(classify(x, shared), (1, 0))

    def test_no_trade_is_missing(self):
        a = list(measure([(300, True, 100, 50), (840, True, 100, 35)], DAY, 495, 1))
        self.assertEqual(report(a)["silent"], 1)
        self.assertEqual(report(a)["two_sides"], 0)
        self.assertIsNone(report(a)["event_gap"])

    def test_reject_duplicate_or_inconsistent_volume(self):
        x = Decision(DAY, 1, 495, 900, 1, 100, 52, 100, 48, 100, 50, 100, 49, 0)
        line = Second(495, 940, 100, 50, 100, 49)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for seconds in ([line, line], [line._replace(sell_q=101)], [line._replace(time=1200)]):
                with (folder / "moves.csv").open("w") as a, (folder / "paired_seconds.csv").open("w") as b:
                    write([(x, seconds)], a, b)
                with self.assertRaisesRegex(ValueError, "second"):
                    load(folder)


class PublishedPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load()

    def test_example(self):
        row, common = next((x, s) for x, s in self.rows if x.market == 895 and x.start == 900)
        self.assertEqual(row.line, (Fraction(465996743, 3866660310) + Fraction(1, 10)) / 2)
        self.assertEqual(row[9:], (426780000, 49073600, 100000000, 9300000, 0))
        self.assertEqual(classify(row), (1, 0))
        self.assertEqual(common, [])

    def test_same_window_comparison_and_missingness(self):
        a = report([(x, s) for x, s in self.rows if x.day == DAY])
        self.assertEqual(a["moves"], a["silent"] + a["buy_only"] + a["sell_only"] + a["two_sides"])
        self.assertEqual((a["two_sides"], a["mean_not_sale"], a["no_sale"]), (931, 69, 34))
        self.assertEqual((a["buy_above_only"], a["sell_above_only"]), (129, 18))
        self.assertEqual((a["matched"], a["raw_buy"], a["raw_sell"]), (409, 104, 75))
        self.assertEqual((a["paired_buy"], a["paired_sell"], a["events"]), (95, 84, 70))
        self.assertAlmostEqual(a["event_gap"], -0.00213840018766)

    def test_documented_dates(self):
        article = Path(__file__).resolve().parents[1] / "docs" / "price-recovery.md"
        lines = [line.split("|")[1:-1] for line in article.read_text(encoding="utf-8").splitlines()
                 if line.startswith("| 2026-")]
        self.assertEqual(len(lines), 5)
        for day, *values in lines:
            a = report([(x, s) for x, s in self.rows if x.day == day.strip()])
            keys = ("moves", "two_sides", "buy", "pooled", "sell", "mean_not_sale", "no_sale")
            self.assertEqual([int(v.strip().replace(",", "")) for v in values], [a[k] for k in keys])
