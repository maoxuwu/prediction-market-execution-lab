"""Finite probability checks and independent reconstruction of the eleven dates."""

from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
from unittest import TestCase

from research import czech, czech_decisions, streak
from research.streak_chart import chart


class ProbabilityTests(TestCase):
    def test_vertices_of_the_null(self):
        # The simplex cut by a single half space has vertices on at most two strings.
        for n in range(1, 5):
            points = list(product((0, 1), repeat=n))
            for t in (F(1, 3), F(1, 2), F(3, 4)):
                pay = [sum(p) - n * t for p in points]
                best = [F(int(x <= 0)) for x in pay]
                for i, j in combinations(range(len(points)), 2):
                    if pay[i] * pay[j] < 0:
                        w = pay[j] / (pay[j] - pay[i])
                        best[i] = max(best[i], w)
                        best[j] = max(best[j], 1 - w)
                for p, v in zip(points, best, strict=True):
                    self.assertEqual(streak.mass(n, sum(p), t), v)

    def test_probability_of_a_specific_string(self):
        self.assertEqual(streak.mass(13, 12), F(13, 16))
        self.assertEqual(F(13, 16) * 12, F(3, 4) * 13)
        self.assertEqual(streak.mass(4, 3), 1)
        self.assertEqual(streak.mass(7, 0), 1)
        self.assertEqual(streak.mass(0, 0), 1)

    def test_duplicating_a_batch_gives_no_extra_date(self):
        self.assertEqual(streak.mass(1, 1), streak.mass(25, 25))
        self.assertNotEqual(streak.mass(1, 1) ** 25, streak.mass(25, 25))

    def test_reject_bad_inputs(self):
        for n, hits, t in ((-1, 0, F(1, 3)), (2, 3, F(1, 2)), (2, True, F(1, 2)),
                           (2, 1, F(1)), (1, 0, F()), (2, 1, 0.75)):
            with self.assertRaises(ValueError):
                streak.mass(n, hits, t)
        with self.assertRaises(ValueError):
            streak.Date(2004, 2, 1, 0).probability(2)
        with self.assertRaises(ValueError):
            streak.dates([])
        for h, y in ((F(4, 5), 1), (F(1, 2), 2)):
            with self.assertRaises(ValueError):
                streak.dates([czech.Prediction(2004, F(1, 2), F(9, 10), h, y)])

    def test_tie_is_a_loss_call(self):
        t = F(3, 4)
        rows = [czech.Prediction(2004, F(1, 2), q, t, 1) for q in (t, t + F(1, 100))]
        self.assertEqual(streak.dates(rows), [streak.Date(2004, 1, 0, 0)])


class ArchiveTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictions = czech.replay(czech.load())
        cls.dates = streak.dates(cls.predictions)
        cls.path = list(streak.ceilings(cls.dates))

    def test_old_decision_table(self):
        decisions = czech_decisions.decisions(self.predictions, F(3, 4))
        self.assertEqual(len(self.dates), 11)
        self.assertEqual(len(self.predictions), 284)
        self.assertEqual(sum(x.n for x in self.dates), 94)
        self.assertEqual(sum(x.unknown for x in self.dates), 1)
        self.assertEqual(sum(x.hits for x in self.dates), 90)
        for d in self.dates:
            y = decisions[d.year]
            self.assertGreater(y.historical, y.lead)
            self.assertEqual((d.hits, d.misses), (y.corrected, y.spoiled))
            self.assertEqual(y.n * (y.historical - y.lead), F(d.hits - 3 * d.misses, 4))

    def test_path_from_three_nonperfect_counts(self):
        p = F(3, 4) ** 8 * F(13, 16) * F(6, 7) * F(5, 6)
        last = self.path[-1]
        self.assertEqual(p, F(426465, 7340032))
        self.assertEqual(last.missing_win, 1 / p)
        self.assertEqual(last.observed, last.missing_win)
        self.assertEqual(last.missing_loss, F(8, 9) / p)
        self.assertLess(last.missing_win, 20)
        self.assertLess(self.path[-2].perfect, 20)
        self.assertGreater(last.perfect, 20)

    def test_void_is_counted_once(self):
        row, = (x for x in self.dates if x.unknown)
        self.assertEqual(row, streak.Date(2016, 8, 0, 1))
        self.assertEqual(row.probability(0), F(27, 32))
        self.assertEqual(row.probability(1), F(3, 4))
        self.assertEqual(row.probability(None), F(3, 4))

    def test_historical_chart(self):
        saved = Path(__file__).resolve().parents[1] / "docs" / "streak.svg"
        self.assertEqual(chart(self.path) + "\n", saved.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            chart(self.path[:-1])
