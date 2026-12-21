import unittest
from fractions import Fraction as F
from pathlib import Path

from research.caps import Batch, fit
from research.cost_drift import CASES, curve, infimum, loss, periods, permitted, supremum
from research.cost_drift_chart import chart
from research.czech import load


def actual(day, t):
    def cost(column):
        values = [t * (1 - y) if p > t else (1 - t) * y
                  for p, y in day.valid(column)]
        return sum(values) / len(values)
    return cost(3) - cost(0)


def window(first, second, width):
    # Independent search. Move a closed window from left to right. Inside
    # an open stretch the optimal value cannot decrease. Test the limit
    # before each edge crosses a knot. A piece ending at the lower edge
    # is still available in this limit.
    top = {F(1)}
    for p in first + second:
        top.add(p.right)
        if p.right + width < 1:
            top.add(p.right + width)
    best = F()
    for hi in top:
        value = sum(max(p.value(min(hi, p.right))
                        for p in line if p.left < hi and p.right >= hi - width)
                    for line in (first, second))
        best = max(best, value)
    return best


class CostDrift(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = fit(load())
        cls.lines = periods(cls.days, 5)

    def test_endpoints_and_signed_cost(self):
        self.assertEqual(sum(len(d.valid(0)) for d in self.days), 283)
        for day in self.days:
            parts = curve([day], 1)
            self.assertGreater(supremum(parts), 0)
            for p in parts:
                for t in (p.left, (p.left + p.right) / 2):
                    self.assertEqual(loss(parts, t), actual(day, t))
            self.assertEqual(loss(parts, 1), 0)

    def test_common_curve(self):
        n = len(self.days)
        full = curve(self.days, n)
        self.assertEqual(supremum(full), 0)
        self.assertEqual(permitted(*self.lines, F()), 0)
        twice = sum((p.right - p.left) * (p.value(p.right) + p.value(p.left)) for p in full)
        self.assertEqual(twice, sum(d.brier(3) - d.brier(0) for d in self.days) / n)
        self.assertAlmostEqual(float(twice), -0.016990354, places=9)

    def test_four_pairings(self):
        a, b = self.lines
        values = []
        for x, y in CASES:
            value = loss(a, x) + loss(b, y)
            direct = sum(actual(d, x if d.year <= 2012 else y) for d in self.days)
            self.assertEqual(value, direct / len(self.days))
            values.append(value)
        self.assertEqual(values[:3], [-F(3913, 653400), -F(12851, 2123550), F(6563, 2831400)])
        self.assertEqual(sum(values[:2]), sum(values[2:]))
        self.assertLess(values[3], 0)

    def test_strict_boundary(self):
        a, b = self.lines
        gap = F(75629, 5765760)
        self.assertEqual(infimum(a, b), gap)
        self.assertEqual(window(a, b, gap), 0)
        self.assertGreater(window(a, b, gap + F(1, 10**12)), 0)
        self.assertEqual(loss(a, F(5159, 10000)) + loss(b, F(5291, 10000)),
                         F(266059, 849420000))
        for width in (gap, gap + F(1, 10**12), F(1)):
            self.assertEqual(permitted(b, a, width), window(a, b, width))

    def test_smallest_cut(self):
        gaps = [(infimum(*periods(self.days, j)), d.year)
                for j, d in enumerate(self.days[:-1], 1)]
        gap, year = min(gaps)
        self.assertEqual(year, 2008)
        self.assertAlmostEqual(float(gap), 0.007880237, places=9)

    def test_half_open_jump_and_mask(self):
        q, r = (F(1, 4), F(1, 2), F(1, 4)), (F(1, 2), F(1), F(1))
        day = Batch(2000, (q, (), (), r), (0, 1, None))
        parts = curve([day], 1)
        self.assertEqual(loss(parts, F(1, 4)), F(1, 8))
        self.assertEqual(loss(parts, F(1, 2)), -F(1, 4))
        self.assertEqual(supremum(parts), F(1, 4))
        self.assertEqual(infimum(parts, parts), 0)
        good = curve([Batch(2000, (q, (), (), r), (1, 1, None))], 1)
        self.assertIsNone(infimum(good, good))
        with self.assertRaises(ValueError):
            curve([Batch(2000, (r, (), (), q), (1, 1, None))], 1)
        with self.assertRaises(ValueError):
            periods(self.days, 0)

    def test_figure(self):
        path = Path(__file__).resolve().parents[1] / "docs" / "cost-drift.svg"
        self.assertEqual(chart(*self.lines) + "\n", path.read_text(encoding="utf-8"))
