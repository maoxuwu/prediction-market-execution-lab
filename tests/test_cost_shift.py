"""Independent checks based on individual calls, with no numerical quadrature."""
import unittest
from fractions import Fraction as F
from pathlib import Path

from research.czech import Prediction, annual, load, mean, replay
from research.czech_decisions import decisions
from research.cost_shift import (BUDGET, GUIDE, Line, absolute_area, compare, curve,
                                 integral, periods, residual)
from research.cost_shift_chart import chart


def call_area(p, won, lo, hi):
    """Integrate the cost of a single forecast clipped to one interval."""
    switch = max(lo, min(p, hi))
    if won:
        return (hi - switch) * (1 - (hi + switch) / 2)
    return (switch - lo) * (switch + lo) / 2


def direct(groups, a, b):
    return mean(mean(call_area(p.q, p.won, a, b) - call_area(p.h, p.won, a, b)
                     for p in day) for day in groups)


class CostShiftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pred = replay(load())
        cls.groups = periods(cls.pred)
        cls.reports = {name: compare(curve(g)) for name, g in cls.groups.items()}

    def test_population(self):
        early, late = self.groups["Early"], self.groups["Late"]
        self.assertEqual([day[0].year for day in early], list(range(2004, 2013, 2)))
        self.assertEqual([day[0].year for day in late], list(range(2014, 2025, 2)))
        self.assertEqual(sum(map(len, early + late)), 283)
        self.assertEqual(sum(p.won is None for p in self.pred), 1)

    def test_brier_identity(self):
        for name, groups in self.groups.items():
            annuals = annual([row for day in groups for row in day])
            self.assertEqual(2 * self.reports[name].uniform, mean(r.change for r in annuals))

    def test_threshold_equality_and_adjacent_calls(self):
        for name, groups in self.groups.items():
            lines = curve(groups)
            sample = [r for day in groups for r in day]
            for t in (F(2, 5), F(8397, 14014), F(3, 4), F(999, 1000)):
                by_year = decisions(sample, t)
                score = next(l(t) for l in lines if l.start <= t < l.end)
                self.assertEqual(score, mean(x.lead - x.historical for x in by_year.values()), name)

    def test_witnesses_use_the_original_rows(self):
        for name, groups in self.groups.items():
            c = self.reports[name]
            base = direct(groups, F(), F(1))
            change = direct(groups, F(".35"), F(".60")) - direct(groups, F(".60"), F(".85"))
            self.assertEqual(c.band_example, base + change / 2)
            for start, value in ((599, c.distance_example), (600, c.shifted_example)):
                x = F(start, 1000)
                loss = direct(groups, x, x + F(".099"))
                gain = direct(groups, x - F(".001"), x)
                self.assertEqual(value, base - loss + 99 * gain)

    def test_distances(self):
        self.assertEqual(F(".125") * F(".25"), F(".03125"))
        self.assertLess(F(".099") * F(".05"), BUDGET)
        self.assertGreater(F(".03125"), BUDGET)
        self.assertEqual(100 * F(".001") + F(".9"), 1)

    def test_who_wins(self):
        early = self.reports["Early"]
        self.assertGreater(early.band_example, 0)
        self.assertGreater(early.distance_example, 0)
        self.assertLess(early.shifted_example, 0)
        for name in ("Late", "All"):
            c = self.reports[name]
            self.assertLess(max(c.band_example, c.distance_example, c.shifted_example), 0)

    def test_continuous_guide(self):
        self.assertEqual((GUIDE[0][0], GUIDE[-1][0]), (0, 1))
        for (a, x), (b, y) in zip(GUIDE, GUIDE[1:]):
            self.assertGreater(b, a)
            self.assertLessEqual(abs((y - x) / (b - a)), F(1, 2))
        for c in self.reports.values():
            self.assertEqual(c.joint_upper, c.uniform + (c.residual + BUDGET) / 2)
            self.assertLess(c.joint_upper, F("-.00099"))

    def test_absolute_area(self):
        self.assertEqual(absolute_area(F(0), F(1), F(1), F(-2)), F(5, 6))
        self.assertEqual(absolute_area(F(0), F(1), F(-3), F(-1)), 2)
        self.assertEqual(absolute_area(F(0), F(1), F(0), F(1)), F(1, 2))
        line = Line(F(0), F(1), F(1), F(-1, 2))
        self.assertEqual(residual([line], ((0, F(0)), (1, F(0)))), F(1, 4))

    def test_same_forecast_and_endpoints(self):
        for q, h in ((F(0), F(1)), (F(1), F(0)), (F(".35"), F(".35"))):
            for y in (0, 1):
                groups = [[Prediction(2012, F(".60"), q, h, y)]]
                self.assertEqual(integral(curve(groups)), ((q - y)**2 - (h - y)**2) / 2)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            curve([[]])
        with self.assertRaises(ValueError):
            curve([[Prediction(2008, F(".6"), F(0), F(1), None)]])
        with self.assertRaises(ValueError):
            periods([])
        with self.assertRaises(ValueError):
            integral([], F(".9"), F(".2"))
        with self.assertRaises(ValueError):
            residual([], ((0, 0), (1, 1)))
        with self.assertRaises(ValueError):
            residual([], ((0, 0), (0, 0), (1, 0)))

    def test_exact_figure(self):
        expected = Path(__file__).resolve().parents[1] / "docs" / "cost-shift.svg"
        self.assertEqual(chart(curve(self.groups["Early"])) + "\n", expected.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            chart(curve(self.groups["Late"]))


if __name__ == "__main__":
    unittest.main()
