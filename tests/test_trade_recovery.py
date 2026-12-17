import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from research.rebuild_recovery import measure, write, write_history
from research.recovery import (
    Decision, History, Second, classify, controls, load, mix_counts, mix_group, report, weight_test, with_history,
)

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

class TradeMix(unittest.TestCase):
    def test_exact_line_and_no_future_input(self):
        # Slow 58c, fast 50c. At the old 75% buy share the fast prices give exactly 54c.
        past = [(290, True, 300, 174), (829, False, 100, 58), (830, True, 100, 58),
                (889, False, 100, 42), (890, True, 900, 90)]
        future = [(900, True, 900, 513), (1199, False, 100, 41)]
        x, _, h = next(measure(past, DAY, 495, 1, history=True))
        y, _, after = next(measure(past + future, DAY, 495, 1, history=True))
        self.assertEqual(h, after)
        self.assertEqual(x.line, Fraction(54, 100))
        self.assertTrue(weight_test(x, h))
        self.assertTrue(weight_test(y, after))
        self.assertFalse(weight_test(x, h._replace(slow_buy_q=299)))
        self.assertEqual(mix_counts([(x, h, False)])["paired"], 0)
        r = mix_counts([(y, after, False)], 100)
        self.assertEqual((r["mixed"], r["fixed"], r["both_down"]), (1, 0, 1))
        self.assertEqual(mix_counts([(y, after, False)], 101)["paired"], 0)

    def test_complement_and_absent_side(self):
        tape = [(410, False, 200, 80), (850, True, 100, 52), (870, False, 200, 100)]
        x, _, h = next(measure(tape, DAY, 495, 1, history=True))
        self.assertEqual((x.yes, h[2:]), (0, (200, 120, 200, 100)))
        self.assertFalse(weight_test(x, h))
        self.assertIsNone(weight_test(x, h._replace(fast_buy_q=0, fast_buy_u=0)))

    def test_missing_duplicate_extra_or_impossible_residual(self):
        x = Decision(DAY, 1, 495, 900, 1, 100, 52, 100, 48, 0, 0, 0, 0, 0)
        h = History(495, 900, 0, 0, 50, 27)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for items in ([], [h, h], [h, h._replace(start=1200)], [h._replace(fast_buy_q=95)]):
                with (folder / "past_sides.csv").open("w", newline="") as f:
                    write_history(items, f)
                with self.assertRaises(ValueError):
                    with_history([(x, [])], folder)

    def test_example_comparisons_and_intersection(self):
        rows = with_history(load())
        x, h, _ = next(r for r in rows if r[0].market == 1350 and r[0].start == 9300)
        self.assertEqual((x.yes, h.fast_buy_q, h.fast_buy_u), (0, 12510000, 6630300))
        self.assertTrue(weight_test(x, h))
        r = mix_counts(rows)
        self.assertEqual((r["missing_fast_side"], r["paired"], r["both_down"]), (1078, 524, 1))
        self.assertEqual((r["mixed"], r["fixed"], r["lost"], r["added"]), (105, 97, 17, 9))
        keys = ("before", "paired", "mixed", "fixed")
        self.assertEqual([r["can", k] for k in keys], [31, 21, 7, 4])
        self.assertEqual([r["cannot", k] for k in keys], [623, 503, 98, 93])
        large = mix_counts(rows, 50_000_000)
        self.assertEqual([large["can", k] for k in keys], [9, 7, 2, 2])
        nov = mix_counts(row for row in rows if row[0].day == DAY)
        self.assertEqual((nov["paired"], nov["shared"]), (409, 258))

    def test_side_price_at_the_line_in_either_direction(self):
        # Last-minute mean 50c, earlier mean 58c, recovery line 54c.
        x = Decision(DAY, 1, 495, 900, 1, 200, 116, 200, 100, 0, 0, 0, 0, 0)
        h = History(495, 900, 100, 58, 100, 54)
        for cost in (46, 54):
            self.assertEqual(mix_group(x, h._replace(fast_buy_u=cost)), "one")
        self.assertEqual(mix_group(x, h._replace(fast_buy_u=53)), "below")
        self.assertEqual(mix_group(x, h._replace(slow_buy_q=200, slow_buy_u=116)), "old")
        self.assertIsNone(mix_group(x, h._replace(fast_buy_q=0, fast_buy_u=0)))
        self.assertEqual(mix_group(x._replace(buy_q=100, buy_u=99), h), "one")
        self.assertEqual(controls([(x, h, False)])[1:], ([], []))

    def test_common_support_and_weights(self):
        rows = with_history(load())
        counts, days, events = controls(rows)
        original = mix_counts(rows)
        columns = ("before", "paired", "mixed", "fixed", "sell")
        self.assertEqual([counts["old", k] for k in columns], [31, 21, 7, 4, 4])
        self.assertEqual([counts["one", k] for k in columns], [72, 56, 19, 17, 16])
        self.assertEqual([counts["below", k] for k in columns], [551, 447, 79, 76, 66])
        for k in columns[:-1]:
            self.assertEqual(original["cannot", k], counts["one", k] + counts["below", k])
        self.assertEqual((len(days), len(events)), (4, 9))
        self.assertEqual([sum(e[g] for e in events) for g in ("old", "one")], [11, 18])
        self.assertEqual(sum(e["mixed"] for e in events) / len(events), Fraction(5, 27))
        self.assertEqual(sum(e["sell"] for e in events), 0)
        self.assertEqual(sum(e["fixed"] for e in events), 0)
