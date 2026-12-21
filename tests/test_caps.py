import unittest
from fractions import Fraction as F
from itertools import product
from math import inf
from pathlib import Path

from research.caps import (
    Batch, close_calls, experiment, fit, gap, issue, reflect, stress, translate, variants,
)
from research.caps_chart import chart
from research.czech import load, mean, replay


class Caps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load()
        cls.days = fit(cls.rows)
        cls.changes = stress(cls.rows, cls.days)
        cls.base = gap(cls.days)

    def test_water_level(self):
        # Check every grid shift directly, including ties and a saturated column.
        values = [F(i, 5) for i in range(5)]
        cap = values[-1]
        for xs in product(values, repeat=3):
            for step in range(9):
                out = tuple(min(cap, x + F(step, 10)) for x in xs)
                self.assertEqual(translate(xs, sum(out), cap), out)
        for a, t in (((), 0), ((F(1),), 1), ((F(1, 2),), 0), ((F(1, 3),), 1)):
            with self.assertRaises(ValueError):
                translate(a, t, cap)
        with self.assertRaises(ValueError):
            issue((F(1, 2),), F(1, 2), 3)

    def test_matched_forecast_sums(self):
        raw = replay(self.rows)
        self.assertEqual(len(raw), 284)
        for k, day in enumerate(self.days, 4):
            rows = [x for x in raw if x.year == day.year]
            q, floor, loose, tight = day.forecasts
            self.assertEqual(q, tuple(x.q for x in rows))
            self.assertEqual(floor, tuple(max(x.h, x.q) for x in rows))
            for xs, cap in [(loose, 1), (tight, F(k + 1, k + 2))]:
                self.assertEqual(sum(xs), sum(floor))
                shift = max(x - y for x, y in zip(xs, q, strict=True))
                self.assertGreaterEqual(shift, 0)
                self.assertEqual(xs, tuple(min(cap, y + shift) for y in q))
            self.assertEqual(day.difference(), day.brier(2) - day.brier(3))

    def test_scored_support(self):
        self.assertEqual([d.year for d in self.days], list(range(2004, 2025, 2)))
        issued = [p for d in self.days for p in d.forecasts[2]]
        scored = [z for d in self.days for p, z in d.valid(2) if p == 1]
        self.assertEqual((issued.count(1), scored), (11, [1] * 10))
        self.assertEqual([(d.year, p) for d in self.days
                          for p, z in zip(d.forecasts[2], d.outcomes, strict=True)
                          if z is None], [(2016, 1)])
        self.assertTrue(all(0 < x < 1 for d in self.days for x in d.forecasts[3]))
        self.assertEqual(sum(len(d.valid(2)) for d in self.days), 283)
        self.assertEqual(Batch(0, ((F(1),),), (0,)).log_loss(0), inf)
        for j, (brier, loss) in enumerate(((.159595, .486131), (.151047, .468846),
                                           (.142182, .432074), (.142604, .442477))):
            self.assertAlmostEqual(float(mean(d.brier(j) for d in self.days)), brier, places=6)
            self.assertAlmostEqual(mean(d.log_loss(j) for d in self.days), loss, places=6)

    def test_single_score_change_independently(self):
        self.assertEqual(len(self.changes), 438)
        self.assertEqual(sum(x.score_only == self.base for x in self.changes), 155)
        self.assertEqual(sum(x.training_only == self.base for x in self.changes), 22)
        scored = []
        for day in self.days:
            pairs = list(zip(day.valid(2), day.valid(3), strict=True))
            for (a, z), (b, _) in pairs:
                delta = 2 * (a - b) * (2 * z - 1) / (len(pairs) * len(self.days))
                scored.append((day.year, self.base + delta))
        self.assertEqual(scored, [(c.year, c.score_only) for c in self.changes if c.year >= 2004])
        for r in self.rows:
            if r.note in ("partial", "void"):
                with self.assertRaises(ValueError):
                    reflect(r)
            else:
                self.assertEqual(reflect(reflect(r)), r)
                self.assertNotEqual(reflect(r).won, r.won)

    def test_signs_and_ranges(self):
        self.assertAlmostEqual(float(self.base), -.000422353075, places=12)
        counts = [[0, 0], [0, 0]]
        for c in self.changes:
            self.assertLess(c.training_only, 0)
            self.assertEqual(c.refit, c.training_only + c.score_only - self.base)
            self.assertNotEqual(c.refit * c.score_only, 0)
            counts[int(c.score_only > 0)][int(c.refit > 0)] += 1
        self.assertEqual(counts, [[405, 7], [1, 25]])
        self.assertEqual(sum(c.infinite for c in self.changes), 10)
        self.assertAlmostEqual(float(min(c.refit for c in self.changes)), -.000596176405, places=12)
        self.assertAlmostEqual(float(max(c.refit for c in self.changes)), .000284767339, places=12)

    def test_both_directions(self):
        for year, number, direct, full in [(2004, 22, -.000077194, .000046681),
                                           (2006, 27, .000002302, -.000012515)]:
            i = [i for i, r in enumerate(self.rows) if r.year == year][number - 1]
            c = experiment(self.rows, self.days, i)
            self.assertAlmostEqual(float(c.score_only), direct, places=9)
            self.assertAlmostEqual(float(c.refit), full, places=9)

    def test_rounding_and_archive_choices(self):
        (i, year, distance), = close_calls(self.rows, self.days)
        self.assertEqual((self.rows[i].year, year, distance), (2014, 2018, 0))
        for sign in [-1, 1]:
            self.assertLess(experiment(self.rows, self.days, i, F(sign, 10**9)).refit, 0)
        a, b = variants(self.rows)
        self.assertAlmostEqual(float(gap(a)), -.000453094, places=9)
        self.assertAlmostEqual(float(gap(b)), -.000410635, places=9)
        self.assertEqual(sum(len(d.valid(3)) for d in b), 280)

    def test_figure(self):
        svg = Path(__file__).resolve().parents[1] / "docs" / "caps.svg"
        self.assertEqual(svg.read_text(encoding="utf-8"), chart(self.base, self.changes) + "\n")
