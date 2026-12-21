"""Exhaustive calendars, forecast equivalence and empirical cutoffs."""

import unittest
from datetime import date, timedelta
from fractions import Fraction
from itertools import product
from pathlib import Path
from xml.etree import ElementTree

from research import report_dates as rd
from research import retention


class Information(unittest.TestCase):
    def test_strict_comparison(self):
        t = date(2020, 2, 5)
        dates = tuple(t - timedelta(days=k) for k in (4, 3, 1, 0, -1))
        self.assertEqual(dict(rd.available(dates, t, 3)), {1: 3, 3: 1, 5: 3, 7: 0})
        self.assertEqual(dict(rd.available(dates, t, 0)), {7: 0})
        for bad in (-1, 366, True, .5):
            with self.assertRaises(ValueError):
                tuple(rd.available(dates, t, bad))
        with self.assertRaises(ValueError):
            rd.fit([], (Fraction(1, 2),))

    def test_enumerate_release_dates(self):
        # Enumerate actual publication dates, then deduplicate visible histories.
        start = date(2012, 1, 1)
        dates = [start + timedelta(days=i) for i in (0, 0, 1, 4)]
        cuts = [start + timedelta(days=i) for i in (1, 2, 4, 5, 6)]
        layers = []
        for j, cut in enumerate(cuts):
            g = rd.Day(cut + rd.GAP, 56, (Fraction(1, 2),), (0,))
            row = tuple(rd.State(m, d, ((j + 3) * m) % 13 - 7, (m * m + j) % 5)
                        for m, d in rd.available(dates, cut, 3))
            layers.append((g, row))
        for d in range(4):
            paths = set()
            for delays in product(range(d + 1), repeat=len(dates)):
                ends = [p + timedelta(days=a) for p, a in zip(dates, delays)]
                paths.add(tuple(sum(1 << i for i, p in enumerate(ends) if p < cut)
                                for cut in cuts))
            self.assertEqual(rd.histories(dates, layers, d), len(paths))
            for w in (0, Fraction(2, 5), 1):
                def value(path):
                    return sum(Fraction(((j + 3) * m) % 13 - 7 + w * ((m * m + j) % 5))
                               for j, m in enumerate(path)) / (rd.SCALE * len(path))
                vals = list(map(value, paths))
                r = rd.solve(layers, d, w)
                self.assertEqual((r.count, r.low, r.high), (len(paths), min(vals), max(vals)))
                for path, extreme in ((r.best, r.low), (r.worst, r.high)):
                    self.assertIn(path, paths)
                    self.assertEqual(value(path), extreme)
                    rd.arrivals(dates, layers, path, d)
        for w in (True, .25, 2, -1):
            with self.assertRaises(ValueError):
                rd.solve(layers, 2, w)
        with self.assertRaises(ValueError):
            rd.solve(layers[::-1], 1)
        with self.assertRaises(ValueError):
            rd.arrivals(dates, layers, (0,) * 5, 1)

    def test_rounding_and_weight_zero(self):
        s = rd.Day(date(2016, 1, 1), 56, (Fraction(1, 2),), (1,))
        layer = [(s, (rd.State(0, 0, -1, 1),))]
        self.assertEqual(rd.solve(layer, 0, 0).low, -Fraction(1, rd.SCALE))
        self.assertEqual(rd.solve(layer, 0, 1).low, 0)
        self.assertIsNone(rd.first(layer, 1))
        with self.assertRaises(ArithmeticError):
            rd.first(layer, 0)


class Historical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = rd.panel()
        cls.dates = tuple(g.poll for g in cls.days)
        cls.full = rd.prepare(cls.days)
        cls.early = cls.full[:12]
        cls.late = cls.full[12:]

    def test_forecasts_and_daily_weight(self):
        rows = retention.load()
        checked = 0
        for g, layer in self.full:
            for state in layer:
                days = [x for i, x in enumerate(self.days) if state.visible & (1 << i)]
                selected = {x.poll for x in days}
                history = [r for r in rows if r.day in selected]
                self.assertTrue(all(t < g.poll - rd.GAP for t in selected))
                fitted = rd.fit(days, g.margins)
                for x, (b, p) in zip(g.margins, fitted, strict=True):
                    n, other_b, other_p = retention.forecast(history, float(x))
                    self.assertEqual(n, len(selected))
                    self.assertAlmostEqual(float(b), other_b, delta=1e-14)
                    self.assertAlmostEqual(float(p), other_p, delta=1e-14)
                    checked += 1
                exact = sum((p - y)**2 - (b - y)**2
                            for (b, p), y in zip(fitted, g.labels, strict=True)) / len(g.labels)
                error = exact * rd.SCALE - state.linear - state.quadratic
                self.assertTrue(0 <= error < 2)
        self.assertEqual(checked, 739)
        u = rd.solve(self.full, 0)
        nominal = retention.score(retention.replay(rows))
        self.assertAlmostEqual(float(u.low), nominal.change(1), delta=1e-14)
        self.assertEqual(u.low, u.high)
        self.assertAlmostEqual(float(rd.solve(self.full, 0, 0).low), nominal.linear, delta=1e-14)

    def test_first_caps_and_earlier_days(self):
        for layers, endpoints in [(self.full, (119, 182, 210)), (self.early, (196, 238, None)),
                                  (self.late, (119, 119, 133))]:
            for w, d in zip((0, Fraction(1, 4), 1), endpoints, strict=True):
                self.assertEqual(rd.first(layers, w), d)
                self.assertGreater(rd.solve(layers, 365 if d is None else d - 1, w).low, 0)
                if d is not None:
                    result = rd.solve(layers, d, w)
                    self.assertLess(result.low + Fraction(2, rd.SCALE), 0)
                    rd.arrivals(self.dates, layers, result.best, d)
        self.assertEqual([rd.first(self.full, w, True) for w in (0, Fraction(1, 4), 1)],
                         [119, 119, 189])
        self.assertEqual(rd.first(self.early, separate=True), 350)
        self.assertEqual(rd.first(self.late, separate=True), 119)
        result = rd.solve(self.full, 210)
        arrivals = rd.arrivals(self.dates, self.full, result.best, 210)
        self.assertEqual(arrivals[self.dates.index(date(2021, 5, 6))], date(2021, 12, 2))

    def test_signs_and_counts(self):
        self.assertEqual(sum(len(g.margins) for g, _ in self.full), 38)
        self.assertEqual(sum(len(row) for g, row in self.full), 585)
        for days, expected in ((90, 1492992), (365, 113773156761600000)):
            a = rd.solve(self.full, days)
            self.assertEqual(a.count, expected)
            self.assertEqual(a.count, rd.histories(self.dates, self.full, days))
            rd.arrivals(self.dates, self.full, a.best, days)
            rd.arrivals(self.dates, self.full, a.worst, days)
        self.assertAlmostEqual(float(rd.solve(self.full, 90, 0).low), .000919536744, places=12)
        self.assertAlmostEqual(float(rd.solve(self.full, 90).low), .002323674650, places=12)
        self.assertAlmostEqual(float(rd.solve(self.full, 90).high), .006883838090, places=12)
        self.assertAlmostEqual(float(rd.solve(self.full, 365).low), -.001676203, places=9)

    def test_no_disappearing_reports(self):
        result = rd.solve(self.early, 365)
        self.assertGreater(result.low, 0)
        self.assertLess(result.loose, 0)
        for g, row in self.early:
            vals = sorted(v.linear + v.quadratic for v in row)
            if len(vals) > 1:
                self.assertGreater(vals[1] - vals[0], 2)
        self.assertFalse(list(rd.conflicts(self.dates, self.early, result.best)))
        bad = list(rd.conflicts(self.dates, self.early, result.daily))
        self.assertEqual(len(bad), 7)
        self.assertEqual(len({(a, b) for _, a, b in bad}), 5)
        self.assertIn((date(2016, 6, 16), date(2016, 10, 20), date(2016, 12, 8)), bad)
        with self.assertRaises(ValueError):
            rd.arrivals(self.dates, self.early, result.daily, 365)

    def test_chart(self):
        chart = rd.chart(self.full)
        ElementTree.fromstring(chart)
        saved = Path(__file__).resolve().parents[1] / "docs" / "report-dates.svg"
        self.assertEqual(chart + "\n", saved.read_text())
