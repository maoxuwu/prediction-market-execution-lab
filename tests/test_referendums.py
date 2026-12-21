"""Enumerate individual referendum positions and rebuild training for every score."""

from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
import unittest

from research import referendums as r
from research.referendums_chart import chart


def labelled(row):
    a, b, _ = row.sizes
    k = sum(row.wins[:2])
    for z in combinations(range(a + b), k):
        x = sum(i < a for i in z)
        yield r.Day(row.sizes, (x, k - x, row.wins[2]))


def direct(training, test):
    """Count one term per referendum and per initiative."""
    history = list(training)
    losses = [F(0), F(0), F(0)]
    for row in test:
        def rate(group):
            obs = []
            for h in history:
                n = sum(h.sizes[j] for j in group)
                if n:
                    obs.append(F(sum(h.wins[j] for j in group), n))
            return (1 + sum(obs, F())) / (2 + len(obs))

        p = rate([0, 1])
        q = [rate([j]) for j in range(3)]
        a, b, _ = row.sizes
        center = (a * q[0] + b * q[1]) / (a + b) if a + b else F(1, 2)
        for g, (n, k) in enumerate(zip(row.sizes, row.wins)):
            forecasts = (p, center, q[g]) if g != 2 else (q[g],) * 3
            for i in range(n):
                for j, f in enumerate(forecasts):
                    losses[j] += (f - int(i < k)) ** 2 / sum(row.sizes)
        history.append(row)
    return r.Scores(*(v / len(test) for v in losses))


def enumerate_all(training, test):
    cache = {}
    counts = Counter()
    for path in product(*(labelled(row) for row in test)):
        if path not in cache:
            cache[path] = direct(training, path).gain
        counts[cache[path]] += 1
    return counts


class TestReferendums(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.training, cls.test = r.voting_days(r.swiss.load())
        cls.d = r.distribution(cls.training, cls.test)

    def test_exact_joint_law(self):
        named = enumerate_all(self.training, self.test)
        self.assertEqual(named, Counter({x: n * self.d.constant for x, n in self.d.counts.items()}))
        self.assertEqual(len(named), 16)
        self.assertEqual(sum(named.values()), 5184)
        self.assertEqual(self.d.choices, (2, 2, 3, 3))
        self.assertEqual((self.d.joint_days, self.d.paths, self.d.constant), (7, 16, 144))
        self.assertEqual(named[min(named)], 288)
        self.assertEqual(named[max(named)], 288)
        self.assertEqual(min(named), self.d.observed.gain)
        self.assertEqual(self.d.tail(min(named)), 1)
        self.assertEqual(self.d.tail(max(named)), F(1, 18))

    def test_observed(self):
        self.assertEqual((len(self.training), len(self.test)), (73, 42))
        self.assertEqual(self.d.observed, direct(self.training, self.test))
        s = self.d.observed
        self.assertAlmostEqual(float(s.pooled), 0.12539863835208, places=13)
        self.assertAlmostEqual(float(s.average), 0.12535035132268, places=13)
        self.assertAlmostEqual(float(s.split), 0.12617438013128, places=13)
        self.assertLess(s.average, s.pooled)
        self.assertLess(s.pooled, s.split)

    def test_three_referendums(self):
        cells = r.swiss.load()
        cut = sorted({c.day for c in cells if c.day.year >= 2010}).index(
            next(c.day for c in cells if c.day.isoformat() == "2017-02-12"))
        past = self.training + self.test[:cut]
        row = self.test[cut]
        self.assertEqual(row, r.Day((2, 1, 0), (2, 0, 0)))
        a, b = F(236, 315), F(1283, 1620)
        center = (a * 2 + b) / 3
        daily = r.replay(past, [row])
        self.assertEqual(daily.split, (2 * (a - 1)**2 + b**2) / 3)
        self.assertEqual(daily.average, (2 * (center - 1)**2 + center**2) / 3)
        self.assertAlmostEqual(float(daily.gain / (42 * self.d.observed.gain)), 0.5609753, places=7)

    def test_one_type_absent_and_same_result(self):
        past = [r.Day((1, 2, 2), (1, 0, 1))]
        only = [r.Day((0, 2, 0), (0, 1, 0)), r.Day((0, 0, 2), (0, 0, 1))]
        z = r.distribution(past, only)
        self.assertEqual(z.constant, 2)
        self.assertEqual(z.counts, Counter({F(): 1}))
        tied = r.distribution(past, [r.Day((2, 1, 0), (2, 1, 0))])
        self.assertEqual(tied.observed.gain, F(-2, 81))
        self.assertEqual(tied.choices, ())
        self.assertEqual(tied.tail(tied.observed.gain), 1)

    def test_outcomes_change_future_rates(self):
        test = [r.Day((1, 2, 1), (1, 0, 1)), r.Day((1, 1, 0), (1, 0, 0))]
        d = r.distribution([], test)
        self.assertEqual(d.paths, 4)
        self.assertEqual(d.assignments, 6)
        self.assertEqual(enumerate_all([], test), d.counts)
        self.assertGreater(max(d.counts), 0)
        # With only one date and no past the two forecasts coincide.
        self.assertEqual(r.replay([], test[:1]).gain, 0)

    def test_refuse_inconsistent_experiments(self):
        with self.assertRaises(ValueError):
            r.distribution([], [])
        with self.assertRaises(ValueError):
            r.replay([], [r.Day((1, 2), (1, 0))])
        with self.assertRaises(ValueError):
            r.distribution([], [r.Day((1, 1, 0), (1, 0, 0))] * 14)

    def test_materials(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        svg = chart(self.d)
        self.assertEqual(svg.count("<circle "), 36)
        self.assertEqual((docs / "referendums.svg").read_text(encoding="utf-8"), svg + "\n")
        text = (docs / "referendums.md").read_text(encoding="utf-8")
        for z in (self.d.observed.pooled, self.d.observed.average, self.d.observed.split):
            self.assertIn(f"{float(z):.8f}", text)
        self.assertIn(f"{self.d.assignments:,}", text)
