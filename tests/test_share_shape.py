"""Independent checks on the distributions, prior swap and historical replay."""

import unittest
from fractions import Fraction as F
from pathlib import Path
from xml.etree import ElementTree

from research import czech
from research import share_shape as s
from research.shape_chart import chart


def mean_absolute(x, lower, upper):
    if x < lower:
        return (lower + upper) / 2 - x
    if x > upper:
        return x - (lower + upper) / 2
    return ((x - lower)**2 + (upper - x)**2) / (2 * (upper - lower))


def energy(forecast, y, prior):
    """Exact absolute distances, independently of the CDF-based score."""
    den = forecast.total
    atoms = [(p, F(w, den)) for p, w in forecast.atoms]
    parts = [(a, b, 2 * forecast.unit * w / den) for a, b, w in s.intervals(prior)]
    error = sum(w * abs(p - y) for p, w in atoms)
    error += sum(w * mean_absolute(y, a, b) for a, b, w in parts)
    distance = sum(w * z * abs(p - q) for p, w in atoms for q, z in atoms)
    distance += 2 * sum(w * z * mean_absolute(p, a, b)
                        for p, w in atoms for a, b, z in parts)
    for a, b, w in parts:
        for c, d, z in parts:
            # All intervals are concentric. Condition on the narrower uniform.
            h, r = sorted(((b - a) / 2, (d - c) / 2))
            distance += w * z * (r / 2 + h * h / (6 * r))
    return error - distance / 2


class ShapeTests(unittest.TestCase):
    def test_same_moments(self):
        pair, _ = s.example()
        for prior in s.PRIORS:
            self.assertEqual(s.variance(prior), F(37, 1200))
            self.assertEqual([law.above(prior) for law in pair], [F(5, 6)] * 2)
            self.assertEqual(pair[0].moments(prior), (F(8, 15), F(13, 1200)))
            self.assertEqual(pair[1].moments(prior), (F(37, 60), F(41, 2400)))

    def test_example_and_margin(self):
        (a, o), y = s.example()
        self.assertEqual({x for x, w in a.atoms}, {F(11, 20)})
        self.assertEqual({x for x, w in o.atoms}, {F(27, 40)})
        self.assertEqual([a.above(p, y) for p in s.PRIORS], [F(139, 2640), F(23, 240)])
        self.assertEqual([o.above(p, y) for p in s.PRIORS], [F(633, 880), F(61, 80)])
        self.assertEqual([s.gap((a, o), y, p) for p in s.PRIORS], [F(-37, 14080), F(13, 3840)])

    def test_endpoints_and_ties(self):
        day = ((F(4, 5), F()), (F(3, 5), F(1)), (F(3, 4), F(1, 2)))
        (a, o), _ = s.issue([day] * 4, F(3, 4))
        for model in (a, o):
            self.assertEqual({p for p, _ in model.atoms}, {F(0), F(1, 2), F(1)})
            self.assertEqual(model.above(s.PEAK), F(7, 18))
            self.assertEqual(model.above(s.PEAK, F(1)), 0)

    def test_exact_oracle(self):
        day = [(F(3, 5), F(1, 7)), (F(17, 20), F(4, 9)), (F(7, 10), F(1))]
        past = [day[:1], day, day[1:], day[:2], day]
        for lead in (F(51, 100), F(4, 5), F(97, 100)):
            pair, _ = s.issue(past, lead)
            larger, _ = s.issue([day[:1] * 9] + past[1:], lead)
            for forecast, duplicate in zip(pair, larger, strict=True):
                for prior in s.PRIORS:
                    for y in (F(), F(1, 2), F(4, 9), F(1)):
                        score = s.score(forecast, y, prior)
                        self.assertLessEqual(abs(score - energy(forecast, y, prior)), F(3, s.SCALE))
                        self.assertEqual(score, s.score(duplicate, y, prior))

    def test_invalid_data(self):
        d = [(F(3, 5), F(3, 5))]
        for days in ([d] * 3, [d, d, d, []], [d, d, d, [(F(1), F(1))]]):
            with self.assertRaises(ValueError):
                s.issue(days, F(3, 4))
        for x in (F(1, 2), F(1), 0.6, False):
            with self.assertRaises(ValueError):
                s.issue([d] * 4, x)
        for prior in ((), ((65, F(1)),), ((2, F(2)),), ((2, F(-1)), (3, F(2)))):
            with self.assertRaises(ValueError):
                s.variance(prior)

    def test_outcome_withheld(self):
        data = [czech.Race(2000 + i, F(3, 5), F(11, 20)) for i in range(4)]
        data.extend([czech.Race(2004, F(7, 10), None, "void"),
                     czech.Race(2004, F(3, 4), F(4, 5)),
                     czech.Race(2005, F(7, 10), F(3, 5))])
        sample = s.replay(data)
        self.assertEqual([(e.issued, e.n) for e in sample], [(2, 1), (1, 1)])
        clean = s.replay([r for r in data if r.note != "void"])
        self.assertEqual(s.overall(clean), s.overall(sample))
        self.assertEqual(clean[1], sample[1])

    def test_rounding_bound(self):
        first, second, lead, y = map(lambda x: F(x, 100), [74, 20, 69, 56])
        old = [[(first, second)]] * 4
        base, radius = s.issue(old, lead, rounded=True)
        for sign in (-1, 1):
            e = sign * s.EPS
            # Keep the old printed threshold within one half unit too.
            changed = [[(first + e, second + 2 * e)]] * 4
            other, _ = s.issue(changed, lead - e)
            for prior in s.PRIORS:
                exact = energy(other[1], y + 2 * e, prior) - energy(other[0], y + 2 * e, prior)
                self.assertLessEqual(abs(s.gap(base, y, prior) - exact), radius)


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dates = s.replay(czech.load())

    def test_all_dates(self):
        self.assertEqual(sum(d.n for d in self.dates), 283)
        self.assertEqual(sum(d.issued for d in self.dates), 284)
        self.assertEqual([d.year for d in self.dates if d.peak * d.shelf < 0], [2012])
        peak, shelf, radius = s.overall(self.dates)
        self.assertAlmostEqual(float(peak), -0.00003423256016217, places=15)
        self.assertAlmostEqual(float(shelf), 0.00003336514420173, places=15)
        self.assertLess(max(peak, -shelf) + radius, 0)
        self.assertLess(radius, F(7, 10**6))

    def test_omissions(self):
        def without(year):
            return s.overall([d for d in self.dates if d.year != year])

        p, q, r = without(2012)
        self.assertLess(max(p, -q) + r, 0)
        p, q, r = without(2006)
        self.assertLess(max(p, q) + r, 0)
        p, q, r = s.overall(s.replay(czech.load(), drop_disputed=True))
        self.assertLess(max(p, -q) + r, 0)

    def test_chart(self):
        rendered = chart(self.dates)
        ElementTree.fromstring(rendered)
        target = Path(__file__).resolve().parents[1] / "docs" / "share-shape.svg"
        self.assertEqual(rendered + "\n", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
