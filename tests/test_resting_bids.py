import csv
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from research import order_clocks
from research import resting_bids as b


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fills, cls.tape = b.load()
        cls.missouri = [r for r in cls.fills if r.order == b.CASE]
        cls.first = min(cls.missouri, key=lambda r: r.incoming_ms)

    def test_lag_expiry_replacement_and_strict_price(self):
        tape = [(-930, 100, 19), (-30, 100, 10), (-27, 10, 2), (900, 100, 15)]
        self.assertEqual(list(b.intervals(tape, 932)), [(0, 1), (1, 4), (931, 932)])
        self.assertEqual(list(b.intervals([(1, 20, 3)], 5000)), [(32, 932)])
        self.assertIsNone(b.first_review([(11, 20)], 10, 0))
        self.assertEqual(b.first_review([(11, 20)], 10, 1), 11_000)
        with self.assertRaises(ValueError):
            b.first_review([], 60, 60)

    def test_first_warning_against_direct_search(self):
        # No interval arithmetic. Look back through the actual trade seconds at each review.
        for i, tape in self.tape.items():
            stop = next(r.stop for r in self.fills if r.side == i)
            windows = list(b.intervals(tape, stop))
            for phase in (0, 9, 21, 58, 77, 255, 299):
                def low(t):
                    for s, q, u in reversed(tape):
                        if t - 930 <= s < t - 30:
                            return 5 * u < q
                    return False

                first = next((t * 1000 for t in range(phase, stop, 300) if low(t)), None)
                self.assertEqual(b.first_review(windows, 300, phase), first)

    def test_strict_clock_buffer(self):
        r = self.first._replace(maker_ms=6_000, incoming_ms=22_000)
        self.assertEqual([b.action(r, t, 5000) for t in (999, 1000, 11000, 11001, 11999, 12000, None)],
                         ["skip", "keep", "keep", "pull", "pull", "keep", "keep"])
        self.assertEqual(b.action(r._replace(incoming_ms=4000), 5, 5), "keep")
        with self.assertRaises(ValueError):
            b.action(r, None, -1)

    def test_june_leg_clocks_also_appear_in_larger_study(self):
        june = [r for r in self.fills if r.day.startswith("2026-06")]
        original = Counter((r.micros, r.maker_ms, r.incoming_ms, r.opposite)
                           for _, r in order_clocks.panel())
        common = Counter((r.bought, r.second*1000-r.maker_ms, r.second*1000-r.incoming_ms, r.opposite)
                         for r in june)
        self.assertFalse(common - original)
        self.assertEqual(sum((original - common).values()), 7)

    def test_repeated_order_changes_weight_only_once(self):
        one = self.first._replace(order=1, requested=1000, bought=50, pays=1)
        two = one._replace(order=2, requested=2000, bought=900, pays=0)
        pro, mix = b.gross([one, one, two, two])
        self.assertEqual(pro, 1900 * (b.Fraction(1, 3) - b.Fraction(1, 50)))
        self.assertEqual(pro + mix, 100 - 38)

    def test_first_block_and_order_are_different_clocks(self):
        rows = self.missouri
        self.assertEqual(len(rows), 35)
        self.assertEqual(rows[0].incoming_ms - self.first.incoming_ms, 21)
        first_block = [r for r in rows if r.block == rows[0].block]
        self.assertEqual(sum(r.bought for r in first_block), 1_175_870_000)
        self.assertEqual(b.display(rows), (497, 496, 7_948_300_000, 19_250, 3_810_685, 19_250))
        after = {self.first.side: 1_071_000}
        self.assertEqual(b.exposure(rows, after, 5000)["pull"], 6_642_100_750)

    def test_all_start_offsets(self):
        stop = {r.side: r.stop for r in self.fills}
        windows = {i: list(b.intervals(v, stop[i])) for i, v in self.tape.items()}
        for period, low, high in ((300, -64_134_326, -5_554_200), (60, -26_414_400, -580_400)):
            starts = [0, 0]
            gross = []
            for phase in range(period):
                t = {i: b.first_review(w, period, phase) for i, w in windows.items()}
                for j, delay in enumerate((5000, 30000)):
                    starts[j] += b.action(self.first, t[self.first.side], delay) == "pull"
                gross.append(b.exposure(self.fills, t, 5000)["gross"])
            self.assertEqual(starts, [51, 26])
            self.assertEqual((min(gross), max(gross)), (low, high))

    def test_rejects_overfill_and_repeated_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "partials.csv"
            for two in (self.first, self.first._replace(log=self.first.log+1, bought=self.first.requested)):
                with p.open("w", newline="") as f:
                    csv.writer(f).writerows([b.Purchase._fields, self.first, two])
                with self.assertRaises(ValueError):
                    b.load(p.parent)
