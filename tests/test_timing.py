import csv
import unittest
from collections import Counter, defaultdict
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from research import rebuild_misses, timing
from research.rebuild_timing import bucket, collect, outcome, slow
from research.waiting_book import Book, Update
from research.waiting_snapshots import Snapshot, checked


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

    def test_history_check_keeps_empty_history_separate(self):
        early = summary("a", 5000, 4900)
        later = summary("b", 5000, 0)
        rows = [early, later, replace(later, day="c")]
        counts, switches = timing.history_sensitivity(rows, [later], 100)
        self.assertEqual((counts["Wait"]["thin"], counts["Wait"]["flips"]), (1, 0))
        self.assertFalse(switches["Wait"])
        self.assertEqual(timing.history_sensitivity([], [later], 100)[0]["Now"]["thin"], 1)

    def test_history_check_removes_the_date_from_the_pool_too(self):
        # The test group has no history. Its only signal comes from other groups.
        gain = summary("a", 5000, 4800)
        loss = summary("b", 5000, 0)
        test = summary("c", 0, 0, key=(1, 0, 0))
        rows = [gain, replace(gain, features=(2, 0, 0)), loss, replace(loss, day="d")]
        expected = timing.history_sensitivity(rows, [test], 100)
        self.assertEqual(expected[1]["Wait"], {"a": 1})
        # Change the test outcome and include its own day in the input.
        different = replace(test, neither=0, now_only=1)
        self.assertEqual(timing.history_sensitivity(rows + [test], [different], 100), expected)

    def test_history_check_counts_starts_and_groups_once(self):
        history, test, _ = timing.load()
        counts, switches = timing.history_sensitivity(history, test, 100)
        self.assertEqual(counts["Wait"], dict(starts=42, groups=7, thin=18, thin_groups=3,
                                              flips=24, flip_groups=4))
        self.assertEqual(switches["Wait"], {"2026-05-19": 23, "2026-06-09": 2, "2026-08-04": 1})
        self.assertEqual(counts["Now"], dict(starts=102, groups=15, flips=38, flip_groups=4))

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


class Misses(unittest.TestCase):
    @staticmethod
    def pair(t, price=5100, size=5_000_000, received=None):
        depth = {4800: 5_000_000}, {price: size}
        return [Snapshot(t, received if received is not None else t, yes, depth)
                for yes in (True, False)]

    def reason(self, events):
        book = Book(events, checked)
        self.assertEqual(rebuild_misses.orders(book, 300, 0, 1), (5100, 5100, 0))
        return rebuild_misses.explain(book, 300, 0, 5100)

    def test_expiry_is_strict_and_depends_on_the_check(self):
        self.assertEqual(self.reason(self.pair(274999)), "expired_at_send")
        self.assertEqual(self.reason(self.pair(275000)), "expired_at_arrival")
        current = Book(self.pair(276000), checked)
        self.assertEqual(rebuild_misses.orders(current, 300, 0, 1), (5100, 5100, 5100))
        with self.assertRaises(ValueError):
            rebuild_misses.explain(current, 300, 0, 5100)

    def test_price_uses_the_submitted_limit(self):
        rows = self.pair(299000)
        self.assertEqual(self.reason(rows + self.pair(304000, 5200)), "high_at_send")
        lower = rows + self.pair(304000, 4900)
        self.assertEqual(self.reason(lower + self.pair(305900, 5000)), "high_at_arrival")

    def test_older_evidence_cannot_overrule_later_information(self):
        for new in (self.pair(305100, 5200), self.pair(305100, size=4_999_999),
                    self.pair(305100)[:1]):
            self.assertEqual(self.reason(self.pair(273000) + new), "other")
        tied = self.pair(273000) + self.pair(305100, 5200, received=306000)
        self.assertEqual(self.reason(tied), "expired_at_send")

    def test_two_grids_and_both_sides(self):
        counts = {0: Counter(), 150: Counter()}
        rows = self.pair(275000) + self.pair(423000)
        rebuild_misses.audit({8: rows}, counts)
        self.assertEqual(counts[0], Counter(starts=2, now_only=2, expired_at_arrival=2))
        self.assertEqual(counts[150], Counter(starts=2, now_only=2, expired_at_send=2))

    def test_reconcile_the_saved_calendar_including_the_empty_date(self):
        _, test, days = timing.load()
        path = timing.HOURS.with_name("timing_misses.csv")
        fields = ["date", "shift_seconds", *rebuild_misses.COUNTS]
        rows = list(timing.table(path, fields))
        self.assertEqual([(r["date"], r["shift_seconds"]) for r in rows],
                         [(d, h) for d in days for h in ("0", "150")])
        total = defaultdict(Counter)
        for row in rows:
            counts = {k: int(row[k]) for k in rebuild_misses.COUNTS}
            self.assertGreaterEqual(min(counts.values()), 0)
            self.assertLessEqual(counts["now_only"], counts["starts"])
            self.assertEqual(counts["now_only"], sum(counts[k] for k in fields[4:]))
            total[row["shift_seconds"]].update(counts)
            if row["shift_seconds"] == "0":
                daily = [c for c in test if c.day == row["date"]]
                self.assertEqual(counts["starts"], sum(c.n for c in daily))
                self.assertEqual(counts["now_only"], sum(c.now_only for c in daily))
        self.assertEqual([total["0"][k] for k in fields[2:]], [144, 26, 7, 5, 10, 2, 2])
        self.assertEqual([total["150"][k] for k in fields[2:]], [139, 34, 5, 7, 15, 5, 2])
