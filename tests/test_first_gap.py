import unittest
from datetime import date
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from xml.etree import ElementTree

from research import first_gap as gap, swiss
from research.first_gap_chart import draw


ROOT = Path(__file__).resolve().parents[1]


class FirstGapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history, cls.agenda, cls.ys = gap.sample(swiss.load())
        cls.short = gap.forecast(cls.history, cls.agenda)
        cls.long = gap.forecast(cls.history, cls.agenda, 90)
        cls.i = gap.first(cls.ys)

    def test_calendar(self):
        self.assertEqual((len(self.history), len(self.agenda)), (47, 33))
        self.assertEqual([sum(m == n for _, m in self.agenda) for n in (1, 2, 3)], [16, 13, 4])
        self.assertEqual(sum(self.ys), 1)
        self.assertEqual((self.i, self.agenda[self.i]), (21, (date(2020, 11, 29), 2)))

    def test_single_proposal(self):
        self.assertEqual(self.short[self.i].gap_probability, F(1, 140))
        self.assertEqual(self.long[self.i].gap_probability, F(1, 138))
        self.assertEqual(self.short[self.i].visible, 21)
        self.assertEqual(self.long[self.i].visible, 20)

    def test_first_day(self):
        self.assertEqual(self.short[0].by_low, F(1, 98))
        self.assertEqual(self.short[0].by_high, self.short[0].by_low)
        self.assertEqual(self.short[0].on_low, self.short[0].by_low)

    def test_compound_bounds_without_hidden_results(self):
        high = low = iid = F(1)
        for t, r in enumerate(self.short):
            p = F(1, 2 * (49 + t))
            self.assertEqual(r.visible, t)
            self.assertEqual((r.on_low, r.on_high), (low * p, high * r.proposals * p))
            high *= 1 - p
            low *= 1 - r.proposals * p
            iid *= (1 - p)**r.proposals
            self.assertEqual((r.by_low, r.by_high, r.independent_by), (1 - high, 1 - low, 1 - iid))
            self.assertLessEqual(r.by_low, r.independent_by)
            self.assertLessEqual(r.independent_by, r.by_high)

    def test_exactly_one_gap(self):
        before, now = self.short[self.i - 1:self.i + 1]
        # The individual probability q is the same under each joint law.
        q = now.gap_probability
        for law in ((1 - q, 0, 0, q), (1 - 2 * q, q, q, 0)):
            self.assertEqual(sum(law), 1)
            self.assertEqual((law[1] + law[3], law[2] + law[3]), (q, q))
        self.assertEqual(2 * q * (1 - before.by_low), now.on_high)
        self.assertEqual((1 - before.by_high) * q, now.on_low)

    def test_bounds_strict_cutoff(self):
        # Exactly seven days is still too recent.
        def day(n):
            return date(2020, 1, n)
        agenda = [(day(1), 1), (day(8), 2), (day(9), 1)]
        rows = gap.forecast([date(2018, 1, 1)], agenda)
        self.assertEqual([r.visible for r in rows], [0, 0, 1])
        self.assertEqual(rows[1].on_low, 0)
        self.assertEqual(rows[1].by_low, rows[0].by_low)
        self.assertIsNone(rows[-1].independent_by)

    def test_joint_distribution_with_hidden_day(self):
        dates = [(date(2020, 1, n), 1) for n in (1, 2)]
        last = gap.forecast([date(2019, 1, 1)], dates)[-1]
        # Enumerate all six equally weighted atoms with both marginals 1/6.
        by, on = set(), set()
        for u, v in product(range(6), repeat=2):
            by.add(F(len({u, v}), 6))
            on.add(F(int(u != v), 6))
        self.assertEqual((last.by_low, last.by_high), (min(by), max(by)))
        self.assertEqual((last.on_low, last.on_high), (min(on), max(on)))

    def test_saturating_a_large_day(self):
        dates = [(date(2020, 2, n), 8) for n in (1, 2)]
        a, b = gap.forecast([date(2019, 1, 1)], dates)
        self.assertEqual((a.by_high, b.by_high), (1, 1))
        self.assertEqual(b.on_low, 0)

    def test_first_positive_summary(self):
        self.assertIsNone(gap.first([0, 0]))
        self.assertIn("No gaps", gap.summary(self.short, [0] * len(self.ys)))
        self.assertIn("1/140", gap.summary(self.short, self.ys))
        self.assertIn("26.408%", gap.summary(self.short, self.ys))

    def test_more_recent_day_is_hidden(self):
        self.assertEqual([j for j, r in enumerate(self.long, 1) if r.visible < j - 1],
                         [7, 9, 15, 19, 22, 26, 27])
        r = self.long[self.i]
        self.assertEqual((r.on_low, r.independent_by), (0, None))
        self.assertAlmostEqual(float(r.by_low), 0.1369289403246)
        self.assertAlmostEqual(float(r.by_high), 0.2666977704582)

    def test_future_sizes_do_not_move_a_prefix(self):
        before = self.agenda[:self.i]
        self.assertEqual(gap.forecast(self.history, before), self.short[:self.i])
        self.assertEqual(gap.forecast(self.history, before, 90), self.long[:self.i])

    def test_invalid_calendars_and_observations(self):
        row = self.agenda[0]
        for bad in ([], [row, row], self.agenda[::-1], [(row[0], 0)], [(row[0], True)]):
            with self.assertRaises(ValueError):
                gap.forecast(self.history, bad)
        for bad in ([], self.history[::-1], [row[0]]):
            with self.assertRaises(ValueError):
                gap.forecast(bad, self.agenda)
        for lag in (-1, 0.1, True):
            with self.assertRaises(ValueError):
                gap.forecast(self.history, self.agenda, lag)
        with self.assertRaises(ValueError):
            gap.summary(self.short, self.ys[:-1])
        with self.assertRaises(ValueError):
            gap.summary(self.short, [100] + self.ys[1:])

    def test_reject_training_gap(self):
        for issue in ([], [swiss.Cell(date(2000, 1, 1), "initiative", "none", "-", 1, 0, 1)]):
            with self.assertRaises(ValueError):
                gap.sample(issue)

    def test_article_matches_table(self):
        doc = (ROOT / "docs" / "first-gap.md").read_text(encoding="utf-8")
        cells = [line.split("|")[2].strip() for line in doc.splitlines()
                 if line.startswith("| Will ")]
        v = self.short[self.i]
        scores = ((v.by_low, v.by_high), (v.on_low, v.on_high), (0, v.on_high))
        self.assertEqual(cells, [f"{float(a):.3%} to {float(b):.3%}" for a, b in scores])
        late = self.long[self.i]
        self.assertIn(f"{float(late.by_low):.3%} to {float(late.by_high):.3%}", doc)
        self.assertIn(f"{float(v.independent_by):.3%}", doc)

    def test_chart_reproduces_every_step(self):
        svg = (ROOT / "docs" / "first-gap.svg").read_text(encoding="utf-8")
        self.assertEqual(draw(self.short, self.i, 7), svg)
        for rows, lag in ((self.short, 7), (self.long, 90)):
            figure = ElementTree.fromstring(draw(rows, self.i, lag))
            paths = figure.findall(".//{*}path")
            self.assertEqual(len(paths), 2)
            for j, path in enumerate(paths):
                points = path.get("d")[1:].split()
                self.assertEqual(len(points), 45)
                for i, row in enumerate(rows[:22], 1):
                    x, y = map(float, points[2 * i].split(","))
                    self.assertEqual(x, 110 + 32 * i)
                    bound = (row.by_high, row.by_low)[j]
                    self.assertAlmostEqual((458 - y) / 1080, float(bound), delta=5e-7)
