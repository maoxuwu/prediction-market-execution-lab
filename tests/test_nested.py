"""Check the denominator, the forecast clock and every published omission."""

from dataclasses import replace
from datetime import date
from fractions import Fraction as F
from math import inf, log
from pathlib import Path
from xml.etree import ElementTree
import unittest

from research import nested as n
from research import swiss
from research.nested_chart import draw


class Nested(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = swiss.load()
        cls.records = n.replay(cls.cells)

    def test_panel(self):
        self.assertEqual(n.counts(self.records), (42, 111, 63, 36, 2, 1))
        self.assertEqual(n.replay(reversed(self.cells)), self.records)

    def test_empty_prior(self):
        self.assertEqual(n.smooth([], "initiative", "binary"), (F(1, 2), 0, F(1, 2)))
        self.assertEqual(n.smooth([], "initiative", "split"), (F(3, 8), F(1, 4), F(3, 8)))

    def test_each_date_has_one_unit(self):
        rows = [(0, 1, 0), (7, 0, 2)]
        self.assertEqual(n.smooth(rows, "mandatory", "binary"),
                         (F(4, 9), F(1, 4), F(11, 36)))
        self.assertEqual(n.smooth(rows, "mandatory", "split")[1], F(3, 8))

    def test_structural_zero(self):
        for model in n.MODELS:
            self.assertEqual(n.smooth([(2, 0, 0)], "optional", model), (F(2, 3), 0, F(1, 3)))
            with self.assertRaises(ValueError):
                n.smooth([(1, 1, 1)], "optional", model)

    def test_invalid_counts_dates_and_delay(self):
        for history in ([(0, 0, 0)], [(-1, 1, 1)], [(0, 1)], [(1.5, 0, 1)]):
            with self.assertRaises(ValueError):
                n.smooth(history, "initiative", "split")
        with self.assertRaises(ValueError):
            n.replay(self.cells, omit=date(2009, 1, 1))
        with self.assertRaises(ValueError):
            n.replay(self.cells, lag=-1)
        with self.assertRaises(ValueError):
            n.totals([replace(self.cells[0], form="optional", popular_only=1)])

    def test_equal_date_weight_and_strict_clock(self):
        def cell(d, n0, y, gap):
            return swiss.Cell(date(2012, 1, d), "mandatory", "none", "none", n0, y, gap)
        rows = [cell(1, 1, 1, 0), cell(1, 2, 0, 1), cell(8, 2, 0, 0), cell(9, 1, 1, 0)]
        first, tie, final = n.replay(rows)
        self.assertEqual(first.predictions, tie.predictions)
        self.assertEqual(final.prior_days, 1)
        self.assertEqual(final.probabilities("binary"), (F(4, 9), F(5, 9), F(1, 9)))
        self.assertEqual(n.losses([first, tie], "binary", "gap")[0], F(1, 6))

    def test_future_feedback_is_hidden(self):
        changed = [replace(c, adopted=c.proposals, popular_only=0)
                   if c.day >= date(2020, 11, 29) else c for c in self.cells]
        rows = n.replay(changed)
        before = lambda rr: [(r.day, r.form, r.predictions) for r in rr
                             if r.day <= date(2020, 11, 29)]
        self.assertEqual(before(rows), before(self.records))
        self.assertNotEqual(rows[-1].predictions, self.records[-1].predictions)

    def test_direct_binary_rates(self):
        for r in self.records:
            dates = {c.day for c in self.cells if c.form == r.form and (r.day-c.day).days > 7}
            a, v = F(1), F(1)
            for d in dates:
                group = [c for c in self.cells if c.form == r.form and c.day == d]
                size = sum(c.proposals for c in group)
                a += F(sum(c.adopted for c in group), size)
                v += F(sum(c.adopted + c.popular_only for c in group), size)
            den = 2 + len(dates)
            self.assertEqual(r.probabilities("binary"), (a/den, v/den, (v-a)/den))

    def test_all_models(self):
        for r in self.records:
            a, v, _ = r.probabilities("binary")
            self.assertEqual(r.probabilities("keep_legal")[0], a)
            self.assertEqual(r.probabilities("keep_popular")[1], v)
            self.assertEqual(len({r.probabilities(m)[2] for m in n.MODELS[1:]}), 1)
            for model in n.MODELS:
                x, y, z = r.probabilities(model)
                self.assertTrue(0 < x <= y < 1)
                self.assertEqual(z, y-x)
                if model != "binary":
                    self.assertEqual(z == 0, r.form == "optional")

    def test_two_gap_days(self):
        one, two = [r for r in self.records if r.counts[1]]
        self.assertEqual(one.day, date(2013, 3, 3))
        self.assertEqual(one.probabilities("binary")[2], F(3, 80))
        self.assertEqual(two.day, date(2020, 11, 29))
        self.assertEqual(two.prior_days, 68)
        self.assertEqual(two.probabilities("binary"), (F(31, 280), F(31, 280), 0))
        self.assertEqual(two.probabilities("split"), (F(3, 28), F(4, 35), F(1, 140)))

    def test_no_clipping(self):
        self.assertEqual(n.log_term(0, 0), 0)
        self.assertEqual(n.log_term(1, 0), inf)
        self.assertAlmostEqual(n.log_term(1, F(1, 140)), log(140))
        self.assertEqual(n.losses(self.records, "binary", "gap")[1], inf)

    def test_losses(self):
        expected = ((.126174380131, .415895425732), (.129375693499, .425463044342),
                    (.019473393024, inf), (.126087674270, .415337612934),
                    (.129353664540, .425467678674), (.019255923382, .092329672926))
        actual = [n.losses(self.records, m, e) for m in n.MODELS[:2] for e in n.EVENTS]
        for pair, wanted in zip(actual, expected, strict=True):
            for value, target in zip(pair, wanted):
                self.assertAlmostEqual(float(value), target, places=11)

    def test_every_omission(self):
        res = list(n.influence(self.cells))
        self.assertEqual(len({(r[0], r[1]) for r in res}), 84)
        self.assertTrue(all(x < b for _, _, b, x, _, _ in res))
        losing = [(d, mode) for d, mode, _, _, b, x in res if x >= b]
        self.assertEqual(losing, [(date(2020, 11, 29), m) for m in ("score", "refit")])
        for d, mode, b, x, z, y in res:
            if d == date(2020, 11, 29) and mode == "refit":
                self.assertAlmostEqual(z, .030628103982, places=11)
                self.assertAlmostEqual(y, .033138376201, places=11)

    def test_figure(self):
        chart = draw(self.records)
        path = Path(__file__).resolve().parents[1] / "docs" / "nested.svg"
        self.assertEqual(path.read_text(encoding="utf-8"), chart + "\n")
        svg = ElementTree.fromstring(chart)
        dots = list(svg.iter("{http://www.w3.org/2000/svg}circle"))
        self.assertEqual(len(dots), 66)
        self.assertEqual(sum(x.attrib["r"] == "7" for x in dots), 2)
        self.assertEqual(sum(float(x.attrib["cy"]) == 425 for x in dots), 22)


if __name__ == "__main__":
    unittest.main()
