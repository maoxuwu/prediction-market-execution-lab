from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction as F
import unittest
from xml.etree import ElementTree

from research import retention
from research import shrinkage as study


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.seat = retention.Seat(56, date(2016, 4, 9), .1, 0)
        self.row = study.Inputs(self.seat, 8, F(1), F(1, 4), F(0))

    def test_improvement_can_come_from_the_control(self):
        row = replace(self.row, seat=replace(self.seat, held=1))
        b, u, c, z = row.forecasts(1)
        self.assertEqual((b, u, c, z), (F(3, 10), F(1, 10), F(5, 12), F(1, 3)))
        self.assertLess((z-1)**2, (b-1)**2)
        self.assertGreater((z-1)**2, (c-1)**2)
        self.assertEqual(row.forecasts(F(4, 3))[-1], b)
        self.assertEqual(study.sign_report(study.certificate([row])),
                         "2 nonzero coefficients, all positive")

    def test_equal_rates(self):
        row = replace(self.row, local=self.row.uniform)
        self.assertEqual(study.certificate([row]), (0, 0))
        for x in (F(1, 10**10), 1, 100):
            b, u, c, z = row.forecasts(x)
            self.assertEqual(b, u)
            self.assertEqual(c, z)

    def test_direct_polynomial_identity_and_date_weights(self):
        first = self.row
        second = replace(first, local=F(2, 5), mass=F(7, 3))
        other = replace(first, seat=replace(self.seat, day=date(2016, 4, 10), held=1))
        panel = [first, second, other]
        poly = study.certificate(panel)
        self.assertEqual(poly, study.certificate(panel[::-1]))
        for x in (F(1, 19), F(7, 3), F(27)):
            def value(p):
                return sum(q*x**i for i, q in enumerate(p))

            denominator = 1
            total = 0
            for r, size in zip(panel, (2, 2, 1), strict=True):
                _, _, c, z = r.forecasts(x)
                y = r.seat.held
                delta = ((z-y)**2 - (c-y)**2) / size
                a, b = study.term(r, size)
                self.assertEqual(x*value(a)/value(b), delta)
                denominator *= value(b)
                total += delta
            self.assertEqual(x*value(poly)/denominator, total)
            _, _, control, both = study.scores(panel, x)
            self.assertAlmostEqual(float(total / 2), both - control)

    def test_cutoff_and_unknown_target(self):
        day = self.seat.day
        old = [retention.Seat(55, day-timedelta(days=i), .1, i % 2)
               for i in range(15, 23)]
        extra = replace(old[0], day=day-timedelta(days=14), held=1)
        rows = old + [extra, self.seat]
        q, = study.replay(rows)
        self.assertEqual((q.n, q.mass, q.uniform, q.local), (8, 8, F(1, 2), F(1, 2)))
        r, = study.replay(rows[:-1] + [replace(self.seat, held=1)])
        self.assertEqual(q.forecasts(1), r.forecasts(1))
        with self.assertRaises(ValueError):
            study.replay(rows[1:])

    def test_validation_and_unresolved_sign(self):
        for x in (0, -1, True, 0.3):
            with self.assertRaises(ValueError):
                self.row.forecasts(x)
        for change in (dict(n=3), dict(mass=F(0)), dict(local=F(-1)), dict(uniform=.25)):
            with self.assertRaises(ValueError):
                replace(self.row, **change)
        with self.assertRaises(ValueError):
            study.replay([], "any")
        with self.assertRaises(ValueError):
            study.scores([], 1)
        with self.assertRaises(ValueError):
            study.certificate([])
        self.assertIn("mixed", study.sign_report((-1, 2)))
        self.assertIn("identical", study.sign_report((0, 0)))


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = retention.load()
        cls.data = {name: study.replay(cls.source, name) for name in ("ignore", "target", "refit")}

    def test_inputs_and_original_predictions(self):
        data = retention.DATA.read_text(encoding="ascii").splitlines()[1:]
        for row, seat in zip(data, self.source, strict=True):
            self.assertEqual(F(row.split(",")[2]), F(str(seat.margin)))
        for name, rows in self.data.items():
            self.assertEqual((len(rows), len({q.seat.day for q in rows})), (38, 30))
            for p, ref in zip(rows, retention.replay(self.source, name), strict=True):
                self.assertEqual((p.seat, p.n), (ref.seat, ref.prior_days))
                b, u, c, z = p.forecasts(F(p.n, 1)/p.mass)
                self.assertEqual((b, u), (c, z))
                self.assertAlmostEqual(float(b), ref.base)
                self.assertAlmostEqual(float(u), ref.weighted)

    def test_matched_control(self):
        for name, expected in (("ignore", (.260105168285, .252155203823, .2560060719999)),
                               ("target", (.237830455931, .234077361395, .235411985833)),
                               ("refit", (.245277569162, .238456946018, .240904745276))):
            b, _, c, z = study.scores(self.data[name], F(1, 2))
            self.assertLess(c, z)
            self.assertLess(z, b)
            for actual, reference in zip((b, c, z), expected, strict=True):
                self.assertAlmostEqual(actual, reference, places=11)

    def test_omitting_a_score_does_not_refit(self):
        for name, rows in self.data.items():
            _, _, c, z = study.scores(rows, 1)
            self.assertLess(c, z)
            kept = [r for r in rows if r.seat.day != date(2021, 12, 16)]
            _, _, c, z = study.scores(kept, 1)
            self.assertEqual(z < c, name != "ignore")

    def test_full_certificate(self):
        for name, rows in self.data.items():
            coeffs = study.certificate(rows)
            self.assertEqual(len(coeffs), 76 if name == "ignore" else 74)
            self.assertTrue(all(x > 0 for x in coeffs))

    def test_chart(self):
        svg = study.chart(self.data["ignore"])
        self.assertEqual(ElementTree.fromstring(svg).tag, "{http://www.w3.org/2000/svg}svg")
        self.assertIn("-4.10", svg)
        self.assertIn("-7.95", svg)
        with self.assertRaises(ValueError):
            study.chart(self.data["target"])
