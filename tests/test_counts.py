"""Check the count replay against direct enumeration and the single-race study."""

import unittest
from fractions import Fraction as F
from itertools import combinations_with_replacement, permutations, product
from math import prod
from pathlib import Path

from research import counts as c
from research import czech
from research.count_chart import chart


def direct(probabilities):
    law = [F()] * (len(probabilities) + 1)
    for bits in product((0, 1), repeat=len(probabilities)):
        weight = prod(p if z else 1 - p for z, p in zip(bits, probabilities))
        law[sum(bits)] += weight
    return tuple(law)


def history():
    return [
        czech.History((F(1, 2), F(2, 3)), 2),
        czech.History((F(3, 4),), 0),
        czech.History((F(1, 4), F(1, 2), F(3, 4)), 1),
        czech.History((F(1),), 0),
    ]


class Algebra(unittest.TestCase):
    def test_every_mask_and_outcome_including_ties(self):
        past = history()
        leads = (F(3, 4), F(2, 3), F(2, 3), F(9, 10))
        book = c.issue(past, leads)
        for slot, obj in enumerate(book):
            xs = [x for i, x in enumerate(leads) if i + 1 != slot]
            by_date = []
            for old in past:
                def estimate(x):
                    hits = sum((x >= t) + (x > t) for t in old.cuts)
                    return (1 + 4 * F(hits, 2 * len(old.cuts))) / 6

                by_date.append(tuple(estimate(x) for x in xs))
            q = tuple(map(c.mean, zip(*by_date)))
            self.assertEqual(obj.q, q)
            self.assertEqual(obj.independent.mass, direct(q))
            self.assertEqual(obj.shared.mass, tuple(map(c.mean, zip(*map(direct, by_date)))))
            self.assertEqual(obj.shared.expected, sum(q))
            self.assertEqual(obj.independent.expected, sum(q))
            self.assertEqual(obj.historical.mass, direct([F(7, 18)] * len(xs)))
            for z in product((0, 1), repeat=len(leads)):
                outcomes = tuple(None if i + 1 == slot else x for i, x in enumerate(z))
                row = c.settle(1, book, outcomes)
                self.assertIs(row.forecast, obj)
                self.assertEqual(row.observed, sum(x for x in outcomes if x is not None))
                for law, loss in zip(obj.models, row.losses):
                    self.assertEqual(loss, c.mean(
                        (sum(law.mass[j:]) - int(row.observed >= j))**2
                        for j in range(1, len(xs) + 1)))

    def test_law_and_score(self):
        x = c.Law((F(1, 4), F(1, 2), F(1, 4)))
        self.assertEqual(x.at_least(2), F(1, 4))
        self.assertEqual(x.variance, F(1, 2))
        self.assertEqual(x.score(1), F(1, 16))
        self.assertEqual(x.score(0), F(5, 16))
        for bad in (-1, 3, True):
            with self.assertRaises(ValueError):
                x.score(bad)

    def test_exclusions(self):
        xs = [F(3, 4)] * 3
        book = c.issue(history(), xs)
        for labels in [(1, None, None), (0, 2, 0), (True, 0, 0), (1, 1)]:
            with self.assertRaises(ValueError):
                c.settle(9, book, labels)
        for bad in (xs[:1], [0, 1], [F(1, 2)] * 3, [0.75] * 3):
            with self.assertRaises(ValueError):
                c.issue(history(), bad)
        with self.assertRaises(ValueError):
            c.issue(history()[:3], xs)
        with self.assertRaises(ValueError):
            c.issue(history() + [czech.History((F(1),), 1, 1)], xs)

    def test_variance_can_fall_or_rise(self):
        up = [(F(1, 6), F(1, 2)), (F(1, 2), F(5, 6))]
        down = [(F(1, 6), F(5, 6)), (F(1, 2), F(1, 2))]
        for rows, change in [(up, 1), (down, -1)]:
            self.assertEqual(tuple(map(c.mean, zip(*rows))), (F(1, 3), F(2, 3)))
            self.assertEqual(c.mixture(rows).variance, F(4, 9) + F(change, 18))

    def test_sharp_bounds(self):
        tested = 0
        for n in range(1, 7):
            for q in combinations_with_replacement([F(j, 4) for j in range(5)], n):
                for r in range(1, n + 1):
                    for side, v in zip((False, True), c.bounds(q, r)):
                        law = c.witness(q, r, upper=side)
                        self.assertEqual(sum(w for w, z in law), 1)
                        self.assertTrue(all(w > 0 and len(z) == n and set(z) <= {0, 1}
                                            for w, z in law))
                        for i, p in enumerate(q):
                            self.assertEqual(sum(w for w, z in law if z[i]), p)
                        self.assertEqual(sum(w for w, z in law if sum(z) >= r), v)
                        tested += 1
        self.assertEqual(tested, 4620)
        for q in permutations([F(1, 4), F(1, 2), F(3, 4)]):
            self.assertEqual(c.bounds(q, 2), (F(1, 4), F(3, 4)))
        for r in (0, 4, False):
            with self.assertRaises(ValueError):
                c.bounds([F(1, 3)] * 3, r)


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = c.load()
        cls.dates = c.replay(cls.data)

    def test_consistency_with_district_scores(self):
        reference = tuple(czech.elections(czech.replay(self.data)))
        self.assertEqual(len(self.dates), 11)
        self.assertEqual(sum(d.n for d in self.dates), 283)
        for d, (year, rows) in zip(self.dates, reference, strict=True):
            self.assertEqual(year, d.year)
            valid = [r for r in rows if r.won is not None]
            self.assertEqual(tuple(r.q for r in valid), d.forecast.q)
            self.assertEqual(sum(r.won for r in valid), d.observed)
            self.assertGreater(2 * d.observed, d.n)
            self.assertGreater(d.forecast.shared.variance, d.forecast.independent.variance)
            for r in range(1, d.n + 1):
                l, h = c.bounds(d.forecast.q, r)
                for law in d.forecast.models[:2]:
                    self.assertLessEqual(l, law.at_least(r))
                    self.assertLessEqual(law.at_least(r), h)

    def test_scores(self):
        count, majority = c.averages(self.dates)
        self.assertEqual([round(float(x), 8) for x in count],
                         [0.10571058, 0.08885972, 0.08553653])
        self.assertEqual([round(float(x), 8) for x in majority],
                         [0.00839903, 0.03134215, 0.00516901])
        self.assertEqual([d.year for d in self.dates if d.losses[1] >= d.losses[0]], [2020])
        self.assertTrue(all(d.majority[0] < d.majority[1] for d in self.dates))
        for skip in self.dates:
            (a, b, h), _ = c.averages([d for d in self.dates if d != skip])
            self.assertTrue(h < b < a)

    def test_changing_current_and_future_outcomes(self):
        modified = [row if row.year < 2016 else
                    czech.Race(row.year, row.lead, row.lead + F(1, 8))
                    for row in self.data]
        altered = c.replay(modified)
        self.assertEqual(self.dates[:6], altered[:6])
        original = [r for r in self.data if r.year == 2016]
        self.assertEqual((len(original), self.dates[6].n, altered[6].n), (27, 26, 27))
        earlier = [c.history([r for r in rows if r.note != "partial"])
                   for year, rows in c.elections(self.data) if year < 2016]
        book = c.issue(earlier, [r.lead for r in original])
        slot = next(i + 1 for i, r in enumerate(original) if r.won is None)
        self.assertEqual(book[slot], self.dates[6].forecast)
        self.assertEqual(book[0], altered[6].forecast)
        self.assertNotEqual(self.dates[7].forecast, altered[7].forecast)

    def test_figure(self):
        base = Path(__file__).resolve().parents[1]
        self.assertEqual(chart(self.dates), (base / "docs" / "counts.svg").read_text())
