"""Check the variance bound, the optimization certificate and the historical grid."""

from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
from unittest import TestCase

from research import czech, pairwise as p
from research.pairwise_chart import chart


class Contrasts(TestCase):
    def test_four_position_example(self):
        rows = list(p.example())
        self.assertEqual([z for x, z, u in rows],
                         [F(225, 107), F(2809, 1485), F(11, 5), F(2)])
        self.assertEqual([round(float(v), 2) for x, z, v in rows],
                         [292.94, 113.01, 442.59, 186.09])
        path = [p.Reading(x, (v,)) for x, z, v in rows]
        self.assertEqual(p.prefix(path), 0)
        self.assertIsNone(p.prefix(path[1:]))
        self.assertEqual(p.prefix([p.Reading(F(1), (F(160),))]), 1)

    def test_winner_list_coin_toss(self):
        q = (F(4, 5), F(4, 5), F(1, 5), F(1, 5))
        y = (1, 1, 0, 0)
        self.assertEqual(p.factor(p.plan(q, 0), y), F(289, 61))
        both = p.plan(q, 1)
        self.assertEqual(p.factor(both, y), F(32, 17))
        self.assertEqual(p.factor(both, y[::-1]), F(2, 17))

    def test_repeated_values_and_a_change_of_active_set(self):
        self.assertEqual(p.plan([1] * 3, F(1, 3)).weights, (0, 0, 0))
        q = [0, F(2, 5), F(3, 5), F(4, 5)]
        self.assertEqual(p.plan(q, F(3, 10)).weights,
                         (F(-56, 45), 0, F(16, 315), F(376, 315)))
        self.assertEqual(p.plan([0, 0, 1, 1], 1).weights, (F(-1, 2),) * 2 + (F(1, 2),) * 2)

    def test_certificate(self):
        # First-order condition for the maximum of a concave function.
        for q in product((0, F(1, 4), F(2, 3), 1), repeat=4):
            for cap in (F(), F(1, 5), F(4, 7), F(99, 100), F(1)):
                prepared = p.plan(q, cap)
                w = prepared.weights
                self.assertEqual(sum(w), 0)
                self.assertEqual(sum(x * u for x, u in zip(w, q)), prepared.variance)
                if min(q) == max(q):
                    self.assertEqual(prepared.variance, 0)
                    continue
                width = cap * sum(map(abs, w))
                active = {4 * x - (1 - cap) * u - width * (1 if u > 0 else -1)
                          for x, u in zip(q, w) if u}
                self.assertEqual(len(active), 1)
                center, = active
                for x, u in zip(q, w):
                    if not u:
                        self.assertLessEqual(abs(4 * x - center), width)

    def test_sharp_variance_and_clipping(self):
        q = (0, F(1, 4), F(2, 3), 1)
        outcomes = list(product((0, 1), repeat=4))
        for cap in (F(), F(1, 3), F(3, 4), F(1)):
            plan = p.plan(q, cap)
            w = plan.weights
            law = [(y, (1 - cap) / len(outcomes)) for y in outcomes]
            for side in (False, True):
                law.append((tuple(int((u > 0) == side) for u in w), cap / 2))
            for i in range(4):
                self.assertEqual(sum(v * y[i] for y, v in law), F(1, 2))
                for j in range(i):
                    corr = sum(v * (2*y[i]-1) * (2*y[j]-1) for y, v in law)
                    self.assertLessEqual(abs(corr), cap)
            actual = sum(v * sum(u*z for u, z in zip(w, y))**2 for y, v in law)
            self.assertEqual(actual, plan.variance)
            self.assertLessEqual(sum(v * p.factor(plan, y) for y, v in law), 1)
        self.assertEqual(p.factor(p.plan([0, 1], 0), [1, 0]), 0)

    def test_zero_pairwise_correlation_without_independence(self):
        # Even parity. The first two results determine the third.
        law = [(x, y, x ^ y) for x, y in product((0, 1), repeat=2)]
        self.assertNotIn((1, 1, 1), law)
        for i, j in combinations(range(3), 2):
            self.assertEqual({(y[i], y[j]) for y in law}, set(product((0, 1), repeat=2)))
        plan = p.plan((0, F(1, 2), 1), 0)
        self.assertLessEqual(czech.mean(p.factor(plan, y) for y in law), 1)

    def test_shared_mixture(self):
        v = [F(2), F(), F(1, 2), F(3)]
        # Expand ordinary powers in s, then integrate each monomial.
        terms = [F(1)]
        for step, observed in zip(v, p.mixture(v)):
            terms = [a + (step - 1)*b for a, b in zip(terms + [0], [0] + terms)]
            self.assertEqual(observed, sum(x / j for j, x in enumerate(terms, 1)))
        self.assertEqual(tuple(p.mixture((2, 2)))[-1], F(7, 3))

    def test_void_and_rejections(self):
        for bad in ([], [1.0], [F(-1, 10)], [False]):
            with self.assertRaises(ValueError):
                p.plan(bad, 0)
        for cap in (False, 0.5, -1, 2):
            with self.assertRaises(ValueError):
                p.plan([0, 1], cap)
        prepared = p.plan([0, 1], 0)
        for y in ([0], [None, None], [0, 2], [False, 1]):
            with self.assertRaises(ValueError):
                p.factor(prepared, y)
        for k in (0, 1):
            self.assertEqual(p.factor(prepared, [None, k]),
                             min(p.factor(prepared, [v, k]) for v in (0, 1)))
        with self.assertRaises(ValueError):
            p.evaluate([], 0)
        with self.assertRaises(ValueError):
            tuple(p.mixture([F(-1)]))


class History(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = czech.load()
        cls.days = list(p.elections(cls.rows))
        cls.original = p.grid(cls.days)
        cls.shorter = p.grid(p.elections(cls.rows, 2020))
        cls.removals = p.refits(cls.rows, cls.shorter)

    def test_denominators_and_strict_training(self):
        self.assertEqual([y for y, q, v in self.days], list(range(2004, 2025, 2)))
        self.assertEqual(sum(len(q) for y, q, v in self.days), 284)
        self.assertEqual([y for y, q, v in self.days if None in v], [2016])
        for year in (1996, 2016, 2020, 2024):
            groups = list(p.elections(self.rows, year))
            self.assertEqual(len(groups), 10)
            flat = [(y, x, v) for y, q, wins in groups for x, v in zip(q, wins)]
            self.assertEqual(flat, [(r.year, r.q, r.won)
                                    for r in czech.replay(self.rows, omit=year)])

    def test_grid(self):
        self.assertEqual(len(self.original), 101)
        self.assertEqual([r.cap for r in self.original if r.peak >= 160],
                         [F(i, 100) for i in range(8)])
        self.assertEqual([r.cap for r in self.shorter if r.peak >= 160],
                         [F(i, 100) for i in range(4)])
        for series, expected in ((self.original, [17160.41, 1094.09, 614.30, 173.79, 127.14, 70.09]),
                                 (self.shorter, [1914.26, 177.05, 110.42, 39.96, 31.18, 19.39])):
            self.assertEqual([round(float(series[i].peak), 2) for i in (0, 3, 4, 7, 8, 10)], expected)
        limits = (6, 6, 6, 6, 6, 4, 5, 4, 5, 5, 8, 6, 3, 6, 4)
        self.assertEqual(self.removals, [(y, F(i, 100)) for y, i in zip(czech.YEARS, limits)])

    def test_figure(self):
        expected = Path(__file__).resolve().parents[1] / "docs" / "pairwise.svg"
        self.assertEqual(chart(self.original, self.shorter, self.removals) + "\n",
                         expected.read_text(encoding="utf-8"))
