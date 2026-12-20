import csv
import unittest
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from research import timing
from research.rebuild_timing import bucket, collect, outcome, slow
from research.waiting_book import Update


def change(t, receipt, yes=True, size=5_000_000):
    bid, ask = (4900, 5100)
    return Update(t, receipt, yes, True, bid, ask, not yes, ask if yes else bid, size)


def summary(date, now, wait, key=(0, 0, 0)):
    return timing.Cell(date, key, *outcome(5000, now, wait))


class Inputs(unittest.TestCase):
    def test_feature_boundaries(self):
        self.assertEqual(bucket(1999, 10000, False), (0, 0, 0))
        self.assertEqual(bucket(2000, 10001, False), (1, 1, 0))
        self.assertEqual(bucket(7000, 1, True), (2, 0, 1))

    def test_delay_uses_receipt_window_and_visible_distinct_source_times(self):
        rows = [change(i, i) for i in range(90000, 90004)]
        rows.extend([change(39000, 40000), change(39000, 40000, False)])
        self.assertFalse(slow(rows, 100000))  # exactly one second
        self.assertTrue(slow(rows + [change(39000, 40001)], 100000))
        self.assertFalse(slow(rows + [change(39000, 100000)], 100000))
        self.assertFalse(slow(rows + [change(20000, 39999)], 100000))
        self.assertFalse(slow(rows + [change(100000, 99999)], 100000))
        self.assertFalse(slow(rows + [change(39000, 40001), change(93000, 93000)], 100000))

    def test_deferred_quote_received_at_cut_cannot_set_limit(self):
        cells = defaultdict(lambda: [0] * 8)
        # Both tokens at the same source time confirm just the Yes offer.
        rows = [change(273000, 273000, y) for y in (True, False)]
        rows += [change(304000, 305000, y) for y in (True, False)]
        collect("test", "2026-06-16", {8: rows}, cells)
        self.assertEqual(dict(cells), {
            ("test", "2026-06-16", 1, 1, 0): [0, 0, 0, 1, 0, 0, 0, 0],
        })

    def test_price_improvements_and_missed_buys(self):
        both = summary("a", 5000, 4000)
        self.assertEqual(both.difference(100), 1004000000)
        self.assertEqual(summary("a", 5000, 0).difference(100), -timing.SCALE // 100)
        self.assertEqual(summary("a", 0, 5000).difference(100), timing.SCALE // 100)
        self.assertEqual(summary("a", 0, 0).difference(100), 0)
        self.assertEqual(summary("a", 4000, 5000).difference(100), -both.difference(100))

    def test_duplicate_aggregate_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "cells.csv"
            with timing.CELLS.open() as f:
                rows = list(csv.reader(f))
            with path.open("x", newline="") as f:
                csv.writer(f).writerows(rows + [rows[-1]])
            with self.assertRaisesRegex(ValueError, "repeated"):
                timing.load(path)


class Forecast(unittest.TestCase):
    def test_same_day_future_and_missing_history(self):
        early, late = summary("a", 5000, 4900), summary("b", 5000, 0)
        history = [early, late, replace(late, day="c")]
        self.assertEqual(timing.choose(history, "a", early.features, 100), (False, False))
        self.assertEqual(timing.choose(history, "b", late.features, 100), (True, True))
        self.assertEqual(timing.choose(history, "b", (1, 1, 1), 100), (True, True))

    def test_shrink_and_ties(self):
        missed = summary("a", 5000, 0)
        cheap = summary("a", 5000, 4900, key=(2, 1, 0))
        self.assertEqual(timing.choose([cheap, missed], "b", missed.features, 100),
                         (True, False))
        same = summary("a", 5000, 5000)
        self.assertEqual(timing.choose([same], "b", same.features, 100), (False, False))
        self.assertIsNone(timing.crossover([same]))

    def test_unchanged_decision_when_future_changes(self):
        earlier, later = summary("a", 5000, 4400), summary("b", 5000, 0)
        result = timing.evaluate([earlier], [later], ["b", "c"], 100)
        flipped = timing.evaluate([earlier], [summary("b", 0, 5000)], ["b", "c"], 100)
        self.assertEqual(result["By cell"]["wait"], flipped["By cell"]["wait"])
        self.assertNotEqual(result["By cell"]["passed"], flipped["By cell"]["passed"])
        self.assertEqual(result["Now"]["cents"], Fraction(5, 2))  # silent date retained
        with self.assertRaises(ValueError):
            timing.evaluate([later], [later], ["b"], 100)

    def test_separate_calendar(self):
        history, test, days = timing.load()
        self.assertEqual(len(days), 5)
        self.assertEqual(sum(x.n for x in test), 144)
        self.assertEqual(sum(x.cheaper for x in test), 11)
        self.assertEqual(sum(x.dearer for x in test), 0)
        self.assertEqual(sum(x.now_only for x in test), 26)
        result = timing.evaluate(history, test, days, 100)
        self.assertEqual([(v["wait"], v["cheaper"], v["passed"]) for v in result.values()],
                         [(0, 0, 141), (144, 11, 115), (18, 1, 135), (42, 2, 133)])
        self.assertEqual(result["Wait"]["usd"] - result["Now"]["usd"], Fraction("0.0211242"))
        self.assertLess(result["Wait"]["cents"], result["Now"]["cents"])
        self.assertLess(timing.crossover(test, True), 1)
        self.assertGreater(timing.crossover(test), 1)
        self.assertLess(result["By cell"]["cents"], result["Pooled"]["cents"])
        for day in days:
            diff = result["By cell"]["cents"] - result["Now"]["cents"]
            daily = (result["By cell"][day] - result["Now"][day]) * 100
            n = sum(x.n for x in test if x.day == day)
            self.assertLess(diff * len(days) - Fraction(daily, (n or 1) * timing.SCALE), 0)
