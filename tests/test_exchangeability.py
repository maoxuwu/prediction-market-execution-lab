"""Check the conditional reference and the weaker null against small joint laws."""

import unittest
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from math import comb, prod
from pathlib import Path

from research import czech, exchangeability as e, winners


def vertices(n, common):
    """Enumerate full-rank supports. Zero weights include smaller supports."""
    outcomes = list(product((0, 1), repeat=n))
    if common is None:
        rhs = [1] + [0] * (n - 1)
        columns = [(1, *(x - y[-1] for x in y[:-1])) for y in outcomes]
    else:
        rhs = [1] + [common] * n
        columns = [(1, *y) for y in outcomes]

    size = len(rhs)
    for indices in combinations(range(len(outcomes)), size):
        rows = [list(map(F, row)) for row in zip(*(columns[i] for i in indices), rhs)]
        for j in range(size):
            pivot = next((i for i in range(j, size) if rows[i][j]), None)
            if pivot is None:
                break
            rows[j], rows[pivot] = rows[pivot], rows[j]
            rows[j] = [x / rows[j][j] for x in rows[j]]
            for i, row in enumerate(rows):
                if i != j and row[j]:
                    rows[i] = [x - row[j] * y for x, y in zip(row, rows[j])]
        else:
            if all(row[-1] >= 0 for row in rows):
                yield tuple((outcomes[i], row[-1]) for i, row in zip(indices, rows) if row[-1])


class EqualRates(unittest.TestCase):
    def test_four_seats(self):
        plan = e.prepare([F(4, 5)] * 2 + [F(1, 5)] * 2)
        top, a = e.factors(plan, [1, 1, 0, 0])
        bottom, b = e.factors(plan, [0, 0, 1, 1])
        self.assertEqual((top, bottom), (F(512, 107), F(2, 107)))
        self.assertEqual((top + bottom) / 2, F(257, 107))
        self.assertEqual((plan.required, plan.size), (F(257, 107), 2))
        self.assertEqual((a + b) / 2, 1)
        self.assertEqual(e.divisor(plan, F(3, 4)), F(182, 107))
        self.assertEqual(e.divisor(plan, F(1, 4)), F(182, 107))
        self.assertEqual(e.divisor(plan, F(1, 2)), e.divisor(plan))
        for p in (0, 1):
            self.assertEqual(e.divisor(plan, p), 1)

    def test_all_counts_and_complements(self):
        for n in range(1, 6):
            for q in product((F(1, 5), F(1, 2), F(3, 4)), repeat=n):
                plan = e.prepare(q)
                scores = {}
                totals = defaultdict(F)
                for y in product((0, 1), repeat=n):
                    score, z = e.factors(plan, y)
                    self.assertGreater(z, 0)
                    scores[y] = score
                    totals[sum(y)] += score
                    self.assertEqual(score, comb(n, sum(y)) * winners.independent(q, y).given)
                self.assertEqual(totals, {k: comb(n, k) for k in range(n + 1)})
                self.assertEqual(plan.maximum, max(scores.values()))
                halves = [(v + scores[tuple(1 - t for t in y)]) / 2 for y, v in scores.items()]
                self.assertEqual(plan.required, max(halves))
                self.assertEqual(sum(plan.contrast), 0)

    def test_unknown_common_rate(self):
        plan = e.prepare((F(1, 3), F(3, 4), F(2, 5), F(3, 4)))
        # Three outcomes with disjoint supports give each seat probability 1/3.
        law = ((1, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))
        self.assertEqual(czech.mean(e.factors(plan, y)[1] for y in law), 1)
        self.assertEqual(plan.contrast[1], plan.contrast[3])
        self.assertEqual(plan.contrast[2], 0)
        for b in (0, 1):
            self.assertEqual(e.factors(plan, (b,) * 4), (1, 1))

    def test_all_joint_laws_on_four_districts(self):
        for rate in (None, F(1, 3), F(1, 2), F(3, 4)):
            laws = set(vertices(4, rate))
            if rate is None:
                self.assertEqual(len(laws), 43)
            for law in laws:
                self.assertEqual(sum(w for y, w in law), 1)
                marginals = {sum(w for y, w in law if y[i]) for i in range(4)}
                self.assertEqual(len(marginals), 1)
                if rate is not None:
                    self.assertEqual(marginals, {rate})
            for odds in ((1, 1, 1, 1), (4, 2, 1, 1), (1, 5, 2, 3), (1, 1, 12, 12)):
                q = tuple(F(t, t + 1) for t in odds)
                plan = e.prepare(q)
                scores = {y: comb(4, sum(y)) * winners.independent(q, y).given
                          for y in product((0, 1), repeat=4)}
                best = max(sum(w * scores[y] for y, w in law) for law in laws)
                self.assertEqual(e.divisor(plan, rate), best)

    def test_failure_for_other_size_weights(self):
        # W is 1 at both endpoints. Arbitrary coefficients can break log convexity.
        a = (2, 2, 1)
        c = (1, 1, F(1, 8), F(1, 4))
        scores = {y: c[sum(y)] * prod(x for x, z in zip(a, y) if z)
                  for y in product((0, 1), repeat=3)}
        best = max(sum(w * scores[y] for y, w in law) for law in vertices(3, None))
        paired = max(F(w + scores[tuple(1 - t for t in y)], 2) for y, w in scores.items())
        self.assertEqual((best, paired), (F(5, 3), F(9, 8)))

    def test_no_variation(self):
        plan = e.prepare([F(7, 8)] * 10)
        self.assertEqual((plan.required, plan.maximum), (1, 1))
        for k in range(11):
            self.assertEqual(e.factors(plan, [1] * k + [0] * (10 - k)), (1, 1))

    def test_void_changes_count(self):
        q = (F(1, 4), F(1, 3), F(2, 3))
        plan = e.prepare(q)
        d = e.observe(0, plan, (None, 1, 0))
        fills = [e.factors(plan, (z, 1, 0)) for z in (0, 1)]
        self.assertEqual((d.low, d.high), tuple(sorted(v for v, _ in fills)))
        self.assertEqual(d.contrast, min(z for _, z in fills))
        self.assertNotEqual(d.low, e.factors(e.prepare(q[1:]), (1, 0))[0])

    def test_invalid_inputs(self):
        for q in ([], [F(0)], [1], [0.5]):
            with self.assertRaises(ValueError):
                e.prepare(q)
        plan = e.prepare([F(2, 3), F(1, 2)])
        for p in (True, 0.5, "0.5", -1, F(1001, 1000)):
            with self.assertRaises(ValueError):
                e.divisor(plan, p)
        for y in ((None, None), (1,), (1, -1), (True, 0)):
            with self.assertRaises(ValueError):
                e.observe(0, plan, y)


class Historical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = czech.load()
        cls.days = list(e.replay(cls.rows))
        cls.series = list(e.paths(cls.days))

    def test_timing(self):
        batches = czech.elections(czech.replay(self.rows))
        for (year, group), day in zip(batches, self.days, strict=True):
            self.assertEqual(year, day.year)
            self.assertEqual(day.plan.q, tuple(r.q for r in group))
            outcomes = tuple(r.won for r in group)
            values = []
            for fill in (0, 1):
                y = tuple(fill if t is None else t for t in outcomes)
                values.append(comb(len(y), sum(y)) * winners.independent(day.plan.q, y).given)
            self.assertEqual(sorted(values), [day.low, day.high])

    def test_change_current_results(self):
        rows = [czech.Race(r.year, r.lead, r.lead + (F(1, 4) if r.won else -F(1, 4)))
                if r.year == 2004 else r for r in self.rows]
        other = list(e.replay(rows))
        self.assertEqual(other[0].plan, self.days[0].plan)
        self.assertNotEqual(other[0].low, self.days[0].low)
        self.assertNotEqual(other[1].plan.q, self.days[1].plan.q)

    def test_paths(self):
        self.assertEqual(len(self.days), 11)
        self.assertEqual(sum(len(d.plan.q) for d in self.days), 284)
        self.assertEqual([d.year for d in self.days if d.low < d.high], [2016])
        self.assertEqual([d.year for d in self.days if d.contrast != 1], [2018, 2020])
        _, low, high, adjusted, safe, contrast = self.series[-1]
        self.assertEqual(round(low), 352714764)
        self.assertEqual(round(high), 1938318371)
        self.assertEqual(adjusted, low / prod(d.plan.required for d in self.days))
        self.assertEqual(safe, low / prod(d.plan.maximum for d in self.days))
        self.assertAlmostEqual(float(adjusted * 10**21), 1.20662442)
        self.assertAlmostEqual(float(safe * 10**25), 5.89172534)
        self.assertAlmostEqual(float(contrast), 2.43365817)
        self.assertEqual(self.days[1].plan.size, 13)
        self.assertAlmostEqual(float(self.days[1].plan.required), 1956.79599171)

    def test_reported_elections(self):
        groups = {year: group for year, group in czech.elections(czech.replay(self.rows))}
        self.assertEqual(sum(t.won for t in groups[2006]), 20)
        self.assertEqual(len(groups[2006]), 27)
        for year, expected in ((2018, [(2, 2), (1, 2)]), (2020, [(1, 1), (0, 2)])):
            rows = groups[year]
            q = [r.q for r in rows]
            checks = [(sum(t.won for t in rows if t.q == p), q.count(p)) for p in (max(q), min(q))]
            self.assertEqual(checks, expected)
        d = next(r for r in self.days if r.year == 2016)
        self.assertEqual([round(float(t), 4) for t in (d.low, d.high)], [0.6521, 3.5834])

    def test_chart(self):
        from research.exchange_chart import chart
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(chart(self.series) + "\n", (root / "docs/exchangeability.svg").read_text())
