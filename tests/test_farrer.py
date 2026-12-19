import unittest
from collections import Counter
from dataclasses import replace
from decimal import Decimal as D
from itertools import product

from research import farrer as f
from research import rebuild_farrer as build


class ElectionTest(unittest.TestCase):
    def setUp(self):
        self.steps, self.data = f.load()

    def test_named_station_is_not_next_group(self):
        named, batches = self.data["named"], self.data["batches"]
        self.assertEqual((sum(r[0] for r in named), len(named), len(batches)), (59, 33, 34))
        self.assertEqual([round(v * 100, 3) for v in f.mae(named)], [10.090, 2.445, 2.405])
        self.assertEqual([round(v * 100, 3) for v in f.mae(batches)], [8.440, 7.204])
        self.assertEqual([round(v * 100, 3) for v in f.mae(batches, False)], [8.238, 8.043])

    def test_local_projection_only_uses_known_returns(self):
        # The reported station split 60/40 despite a 50/50 first-choice proxy.
        # The waiting station starts at 30%, so the same correction gives 40%.
        state = {"x": (100, 0, 100, 60), "y": (200, -80, 0, 0), "z": (0, 0, 0, 0)}
        params, pending, mix = build.forecast(state, dict(x=100, y=200, z=100), 100)
        self.assertEqual(set(pending), {"y"})
        self.assertAlmostEqual(mix, 0.40)
        for actual, expected in zip(params, [0.6, 0.5, 0.475, 0.2], strict=True):
            self.assertAlmostEqual(actual, expected)

    def test_updated_estimates_same_choices(self):
        steps = self.steps
        self.assertEqual(len(steps), 47)
        baseline = f.replay(steps, f.prices(steps, "dynamic"))
        picks, orders, tally, balances = baseline
        self.assertEqual(
            tally,
            Counter(priced=46, edge=22, conditional=7, **{"unknown size": 15, "recent price": 2}),
        )
        self.assertEqual([j for j, _, _ in orders], [42, 45, 46, 47, 48, 49, 58])
        self.assertTrue(all(s == f.NO for _, s, _ in orders))
        self.assertEqual(balances, (D("-33.8607922"), D("1.1392078")))
        for method in ("simple", "frozen", "direction"):
            self.assertEqual(f.replay(steps, f.prices(steps, method)), baseline)
        lo, hi, left, right = f.constant_bounds(steps, picks)
        self.assertEqual((lo, hi, left, right), (0, D(".008836"), False, True))
        for p in (lo, hi - D(".00000001"), hi):
            same = f.replay(steps, [p] * len(steps))[0] == picks
            self.assertEqual(same, p < hi)
        # The binding quote was missing size. The stricter price interval is not a fill interval.
        self.assertEqual(f.replay(steps, [hi] * len(steps))[1], orders)

    def test_direction_and_risk(self):
        def run(sd=0.05, **kwargs):
            return f.replay(self.steps, f.prices(self.steps, "dynamic", sd), **kwargs)

        self.assertEqual(run(0.1)[3][1], D("-.6751076"))
        self.assertIsNone(f.constant_bounds(self.steps, run(0.1)[0]))
        self.assertEqual(run(epsilon=D(".02"))[1], [])
        self.assertEqual(run(require_update=True)[3], (0, 0))

    def test_order_before_arrival_no_reusing_same_five(self):
        b = f.quote([520, 510, 100, [1, 100], [1, 100]])
        step = replace(self.steps[0], book=b, arrival=b)
        absent = replace(step, arrival=None)
        worse = replace(step, arrival=f.quote([530, 510, 100, [1, 100], [1, 100]]))
        for sample in (step, absent, worse):
            _, orders, _, balance = f.replay([sample], [D(1)])
            self.assertEqual(orders, [(step.version, f.YES, 520)])
            self.assertEqual(balance[0] > 0, sample == step)
        copy = replace(step, version=step.version + 1, second=step.second + 90)
        self.assertEqual(len(f.replay([step, copy], [D(1)] * 2)[1]), 1)

    def test_same_information_opposite_sides(self):
        step = next(s for s in self.steps if s.version == 46)
        self.assertEqual(step.second, 4189)
        self.assertEqual(step.book.offers, (49, 966))
        for width, side in ((0.05, f.NO), (0.1, f.YES)):
            est = next(f.prices([step], "dynamic", width))
            self.assertEqual(f.choose(step.book, est), side)
        p = f.cost(49) + f.GUARD
        self.assertIsNone(f.choose(step.book, p))
        self.assertEqual(f.choose(step.book, p + D(".00000001")), f.YES)
        with self.assertRaises(ValueError):
            f.quote([500, 525, 100, [1.5, 100], None])
        with self.assertRaises(ValueError):
            f.quote([500, 525, 100, [5, 99], None])

    def test_interval_membership_for_all_action_combinations(self):
        steps = [
            replace(s, book=f.quote([p, 1030 - p, 30, None, None]))
            for s, p in zip(self.steps, (430, 485))
        ]
        for actions in product([f.YES, f.NO, None], repeat=2):
            bounds = f.constant_bounds(steps, actions)
            for i in range(101):
                p = D(i) / 100
                in_set = False
                if bounds:
                    a, b, l, r = bounds
                    in_set = (p > a if l else p >= a) and (p < b if r else p <= b)
                self.assertEqual(in_set, tuple(f.choose(s.book, p) for s in steps) == actions)

    def test_receipt_conflicts_and_missing_depth(self):
        buy = [990, 900, "BUY", 2000, 5000000, 2000, 2200]
        outside = [1000, 920, "BUY", 2000, 0, 1000, 2200]
        self.assertEqual(build.side_at([buy, outside], 1000)[3], (900, 5000000))
        self.assertIsNone(build.side_at([buy, outside], 1001)[3])
        altered = [995, 900, "BUY", 2000, 1000, 2000, 2200]
        self.assertIsNone(build.side_at([buy, altered, buy], 1000)[3])
        self.assertIsNone(build.side_at([buy], 60901))
        self.assertIsNone(build.side_at([buy, altered[:-1] + [2300]], 1000))
        self.assertIsNone(build.evidence({0: [buy], 1: []}, 1))
        with self.assertRaises(ValueError):
            f.quote([500, 500, 100, None, None])
