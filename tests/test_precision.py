"""Checks for precision without retrieving any election files."""

import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from research import czech as c
from research import precision as p
from research.precision_chart import chart


class ReportTests(unittest.TestCase):
    def test_half_open_and_truncated_cells(self):
        self.assertEqual(p.display(F(111, 200), 100), 56)
        self.assertEqual(p.ends(50, 100, None), (401, 403))
        self.assertEqual(p.ends(50, 100, 0), (396, 399))
        self.assertEqual(p.ends(50, 100, 1), (401, 403))
        self.assertEqual(p.ends(100, 100, None), (796, 799))
        self.assertEqual(p.ends(100, 100, 1), (796, 800))
        self.assertEqual(p.ends(0, 100, 0), (0, 3))
        for args in [(49, 100, None), (49, 100, 1), (51, 100, 0),
                     (65, 100, True), (65, 10, None), (50.0, 100, 1)]:
            with self.assertRaises(ValueError):
                p.ends(*args)
        with self.assertRaises(ValueError):
            list(p.reports([], 10))

    def test_finer_grid_with_ties(self):
        # Directly try shares every 1/4000. This is five times finer than
        # the endpoint grid. A query can exactly equal the past threshold.
        def points(mark, side):
            return [i for i in range(max(0, 40 * mark - 20), min(4001, 40 * mark + 20))
                    if (2000 < i < 4000 if side is None else
                        i > 2000 if side == 1 else i < 2000)]

        for a, (b, z), u in product((50, 51, 52), ((50, 0), (50, 1), (51, 1)), (50, 51, 52)):
            values = set()
            for x in points(a, None):
                for y in points(b, z):
                    t = 2000 + x - y
                    for v in points(u, None):
                        values.add((v >= t) + (v > t))
            cards = [p.Report(i, a, b, z) for i in range(4)]
            cards.append(p.Report(4, u, 55, 1))
            _, [(l, r, h, w)] = next(p.ranges(cards, 100))
            self.assertEqual((l, r), tuple(F(1 + 2 * s, 6) for s in [min(values), max(values)]))
            self.assertEqual((h, w), (F(1 + 4 * z, 6), 1))

    def test_clock_and_void(self):
        cards = [p.Report(i, 55, 49, 0) for i in range(4)]
        cards.extend([p.Report(4, 56, 51, 1), p.Report(4, 57, None, None, "void"),
                      p.Report(5, 54, 54, 1)])
        result = dict(p.ranges(cards, 100))
        self.assertEqual(len(result[4]), 2)
        self.assertIsNone(result[4][1][3])
        self.assertEqual(result[5][0][2], F(2, 7))
        cards[4] = p.Report(4, 56, 48, 0)
        other = dict(p.ranges(cards, 100))
        self.assertEqual([t[:3] for t in result[4]], [t[:3] for t in other[4]])
        self.assertNotEqual(result[5], other[5])
        with self.assertRaises(ValueError):
            list(p.ranges(cards + [p.Report(6, 51, None, 0)], 100))


class PrecisionReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = c.load()
        cls.whole, = p.reports(cls.rows, 100)
        cls.fake = p.counterexample(cls.whole)
        cls.scores = c.annual(c.replay(cls.fake))
        cls.output = (p.contrast(cls.rows), c.mean(s.change for s in cls.scores),
                      p.envelope(cls.rows, 100), p.envelope(cls.rows, 1000))

    def test_same_reports_and_known_winners(self):
        self.assertEqual(len(self.fake), 439)
        self.assertEqual(sum(t.note == "disputed" for t in self.fake), 3)
        for mark, row in zip(self.whole, self.fake, strict=True):
            self.assertLessEqual(F(2 * mark.first - 1, 200), row.lead)
            self.assertLess(row.lead, F(2 * mark.first + 1, 200))
            if mark.won is not None:
                y = c.HALF + row.lead - row.threshold
                self.assertLessEqual(F(2 * mark.second - 1, 200), y)
                self.assertLess(y, F(2 * mark.second + 1, 200))
                self.assertEqual(mark.won, int(y > c.HALF))
        for changed in (replace(self.whole[0], first=82), replace(self.whole[0], second=15),
                        replace(self.whole[0], note="void")):
            with self.assertRaises(ValueError):
                p.verify((changed,) + self.whole[1:], self.fake)

    def test_endpoints_and_whole_history(self):
        original, other, whole, tenth = self.output
        self.assertEqual((whole.variants, whole.n, whole.unique), (1, 283, 13))
        self.assertEqual((tenth.variants, tenth.n, tenth.unique), (4, 283, 36))
        self.assertEqual(other, F(1718121064490541575292521, 1287885422261814824448000000))
        self.assertEqual([round(float(x), 8) for x in
                          (original, whole.lower, whole.upper, tenth.lower, tenth.upper)],
                         [-0.01666231, -0.04626021, 0.01786677, -0.02001907, -0.01313082])
        self.assertTrue(whole.lower <= original < 0 < other <= whole.upper)
        self.assertTrue(tenth.lower <= original <= tenth.upper < 0)
        self.assertEqual(sum(r.n for r in self.scores), 283)
        for subset in (self.scores[:5], self.scores[5:]):
            self.assertGreater(c.mean(r.change for r in subset), 0)

    def test_every_forecast_inside_the_corresponding_bounds(self):
        for rows in (self.rows, self.fake):
            predictions = c.replay(rows)
            seen = 0
            for year, group in p.ranges(self.whole, 100):
                for a, b, h, z in group:
                    pred = predictions[seen]
                    self.assertEqual((year, h, z), (pred.year, pred.h, pred.won))
                    self.assertTrue(a <= pred.q <= b)
                    seen += 1
            self.assertEqual(seen, 284)
        reports = list(p.reports(self.rows, 1000))
        differences = [r[0].year for r in zip(*reports, strict=True) if len(set(r)) > 1]
        self.assertEqual(differences, [2006, 2018])

    def test_published_periods(self):
        result, archive, other = p.study(self.rows, periods=True)
        self.assertEqual(result, self.output)
        self.assertEqual([round(float(x), 6) for x in (*archive, *other)],
                         [-0.016585, -0.016727, 0.001926, 0.000840])

    def test_chart(self):
        svg = chart(*self.output) + "\n"
        ET.fromstring(svg)
        path = Path(__file__).parents[1] / "docs" / "precision.svg"
        self.assertEqual(path.read_bytes(), svg.encode())
