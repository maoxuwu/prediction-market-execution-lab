import unittest
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from research import czech as c
from research import czech_decisions as d


class DecisionCosts(unittest.TestCase):
    def test_ties_and_void(self):
        yes = c.Prediction(5, F(2, 3), d.THREE, F(1), 1)
        no = replace(yes, won=0)
        void = replace(yes, q=F(1), won=None)
        result = d.decisions([yes, no, void], d.THREE)[5]
        self.assertEqual(result, d.Decision(2, 1, 1, F(1, 8), F(3, 8), F(1, 8)))
        with self.assertRaises(ValueError):
            d.decisions([void], d.THREE)
        for cost in (0.5, F(), F(1)):
            with self.assertRaises(ValueError):
                d.decisions([yes], cost)

    def test_uniform_choice_is_per_election(self):
        # The best constant is perfect in both elections even though their winners differ.
        a = c.Prediction(5, F(2, 3), F(1), F(1), 1)
        b = replace(a, year=7, won=0)
        panel = d.decisions([a, a, a, b], c.HALF)
        self.assertEqual([x.best_constant for x in panel.values()], [0, 0])
        spans = d.groups({y: r.lead - r.best_constant for y, r in panel.items()})
        self.assertEqual(spans["All"], F(1, 4))
        self.assertEqual(spans["Skip 5"], spans["Late"])
        self.assertEqual(spans["Early"], 0)

    def test_bounds_cover_optional_rows_and_ties(self):
        x = F(3, 4)
        a = c.Race(1, x, F(5, 8))
        b = c.Race(1, x, F(7, 8))
        tie = c.Race(1, F(3, 5), x)
        past = [c.history([r], int(i == 1)) for i, r in enumerate([a, b, b, a])]
        known = [replace(a, year=5), replace(b, year=5)]
        for old, new in product([None, a, b, tie], repeat=2):
            earlier = [replace(r, year=i) for i, r in enumerate([a, b, b, a], 1)]
            if old:
                earlier.append(replace(old, year=2))
            now = known + ([replace(new, year=5)] if new else [])
            for t in (c.HALF, d.THREE):
                lower, upper = d.risk_limits(past, known, int(bool(new)), new.won if new else 0, t)
                pred = c.replay(earlier + now)
                row = d.decisions(pred, t)[5]
                self.assertLessEqual(lower, row.lead - row.best_constant)
                self.assertLessEqual(row.lead - row.best_constant, upper)
                # Also price every exact decision tie as a win.
                other = c.mean((t if p.q >= t else 1 - t) * ((p.q >= t) != p.won) for p in pred)
                self.assertLessEqual(lower, other - row.best_constant)
                self.assertLessEqual(other - row.best_constant, upper)
        with self.assertRaises(ValueError):
            d.risk_limits(past, known, 1, 2, c.HALF)

    def test_brier_as_area(self):
        # Midpoints integrate the linear costs exactly between successive forecasts.
        for p in (F(), F(1, 3), c.HALF, d.THREE, F(1)):
            for winner in (0, 1):
                row = c.Prediction(5, F(3, 4), p, c.HALF, winner)
                cuts = sorted({F(), p, F(1)})
                integral = sum((b - a) * d.decisions([row], (a + b) / 2)[5].lead
                               for a, b in zip(cuts, cuts[1:]))
                self.assertEqual(2 * integral, (p - winner) ** 2)


class ArchiveChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = c.load()
        cls.pred = c.replay(cls.rows)

    def test_reproduction(self):
        self.assertTrue(all(c.HALF < p.h < d.THREE for p in self.pred))
        for t, right, wrong, vs_h, vs_best in (
                (F(1, 4), 0, 0, 0, 0),
                (c.HALF, 26, 35, .016283934920, .016283934920),
                (d.THREE, 90, 3, -.071263097172, -.016705398978)):
            self.assertFalse(any(t in (p.q, p.h) for p in self.pred if p.won is not None))
            panel = d.decisions(self.pred, t).values()
            self.assertEqual(sum(p.n for p in panel), 283)
            self.assertEqual(sum(p.corrected for p in panel), right)
            self.assertEqual(sum(p.spoiled for p in panel), wrong)
            self.assertAlmostEqual(float(c.mean(p.lead - p.historical for p in panel)), vs_h, 11)
            self.assertAlmostEqual(float(c.mean(p.lead - p.best_constant for p in panel)), vs_best, 11)
        scores = d.decisions(self.pred, d.THREE).values()
        self.assertEqual(sum(r.lead < r.best_constant for r in scores), 7)
        self.assertLess(max(d.compare(self.rows, d.THREE).values()), 0)

    def test_comparator_and_2008(self):
        panel = d.decisions(self.pred, d.THREE)
        self.assertEqual(panel[2008], d.Decision(26, 5, 0, F(9, 52), F(23, 104), F(9, 104)))
        self.assertEqual(sum(r.best_constant < r.historical for r in panel.values()), 8)
        equal = d.decisions(self.pred, c.HALF)
        self.assertEqual([y for y, r in equal.items() if r.lead < r.historical], [2020])
        for r in equal.values():
            self.assertEqual(r.best_constant, r.historical)

    def test_chart(self):
        svg = Path(__file__).resolve().parents[1] / "docs" / "czech-decisions.svg"
        self.assertEqual(svg.read_bytes(), (d.chart(self.pred) + "\n").encode())

    def test_three_reversals_and_all_configurations(self):
        self.assertEqual([r.won for r in self.rows if r.note == "disputed"], [1, 1, 1])
        alt = d.compare(d.example(self.rows), d.THREE)
        self.assertEqual(len(alt), 14)
        self.assertEqual([s for s, v in alt.items() if v >= 0], ["Early", "Skip 2020"])
        self.assertEqual(alt["Early"], F(7, 1755))
        self.assertAlmostEqual(float(alt["All"]), -.004888512161, 11)
        for n in range(4):
            for w in range(n + 1):
                lower, _ = d.bounds(self.rows, n, w, c.HALF)
                _, upper = d.bounds(self.rows, n, w, d.THREE)
                self.assertGreater(min(lower.values()), F(434, 100000))
                self.assertLess(upper["All"], 0)
                if n - w == 3:
                    self.assertEqual(upper, alt)
                else:
                    self.assertLess(max(upper.values()), 0)
                    self.assertTrue(all(x <= alt[s] for s, x in upper.items()))


if __name__ == "__main__":
    unittest.main()
