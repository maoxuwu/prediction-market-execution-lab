import unittest
from dataclasses import replace
from datetime import date
from fractions import Fraction as F
from itertools import permutations, product
from math import factorial, prod

from research import counts, swiss, winners as w


class JointScoreTests(unittest.TestCase):
    def test_mix_before_conditioning(self):
        mass, wrong = w.example()
        self.assertEqual(mass, w.Mass(F(5, 32), F(9, 16)))
        self.assertEqual(mass.given, F(5, 18))
        self.assertEqual(wrong, F(3, 10))
        impossible = w.Mass(F(0), F(0))
        with self.assertRaises(ValueError):
            _ = impossible.given
        self.assertEqual(w.blend((F(1, 2),) * 2, (mass, impossible)).given, mass.given)

    def test_all_vectors_against_grid_offsets(self):
        q = (F(1, 8), F(5, 8), F(1, 2))
        # Equal width elementary intervals, each with a distinct midpoint.
        totals = [F(), F(), F()]
        marginals = [[F() for _ in q] for _ in totals]
        for y in product((0, 1), repeat=3):
            laws = w.components(q, y)
            hits = 0
            for order in permutations(range(3)):
                for offset in range(8):
                    start = 0
                    outcome = [0] * 3
                    for j in order:
                        width = int(q[j] * 8)
                        outcome[j] = int((offset - start) % 8 < width)
                        start += width
                    hits += tuple(outcome) == y
            self.assertEqual(laws[2].exact, F(hits, 48))
            for j, law in enumerate(laws):
                totals[j] += law.exact
                for i, bit in enumerate(y):
                    marginals[j][i] += bit * law.exact
        self.assertEqual(totals, [1, 1, 1])
        self.assertEqual(marginals, [list(q)] * 3)
        self.assertEqual(w.components(q, (0, 0, 1))[2].exact, F(7, 24))

    def test_tied_cells_can_be_reordered(self):
        q = (F(2, 5), F(1, 3), F(2, 5))
        a, b = (0, 0, 1), (1, 0, 0)
        self.assertEqual(w.components(q, a), w.components(q, b))
        self.assertEqual(w.components(q, a), w.components(q[::-1], a[::-1]))

    def test_posterior_by_latent_assignments(self):
        q = (F(2, 5), F(1, 3), F(4, 5))
        outcomes = [(1, 0, 1), (0, 1, 0), (1, 1, 0), (0, 0, 0)]
        poly, data = {(0, 0, 0): 1}, []
        for y in outcomes:
            likelihoods = tuple(m.exact for m in w.components(q, y))
            poly = w.update(poly, likelihoods)
            data.append(likelihoods)
            totals = [F()] * 3
            for path in product(range(3), repeat=len(data)):
                likelihood = prod(row[j] for row, j in zip(data, path))
                mass = likelihood * prod(factorial(path.count(j)) for j in range(3))
                for j in range(3):
                    totals[j] += mass * (1 + path.count(j))
            self.assertEqual(w.weights(poly), tuple(x / sum(totals) for x in totals))
        self.assertEqual(w.update(poly, (F(1, 4),) * 3), poly)

    def test_clock_and_permutation(self):
        cells = [swiss.Cell(date(2011, 2, day), "optional", "none", "-", 2, 1, 0)
                 for day in (1, 8, 9)]
        first = list(w.ballot_days(cells))
        self.assertEqual(first, list(w.ballot_days(cells[::-1])))
        second = list(w.ballot_days([replace(cells[0], adopted=2), *cells[1:]]))
        self.assertEqual(first[1], second[1])
        self.assertNotEqual(first[2].independent, second[2].independent)
        self.assertNotEqual(first[2].alternative, second[2].alternative)

    def test_void_is_a_projection(self):
        rows = ((F(1, 5), F(3, 4), F(1, 2)), (F(4, 5), F(1, 2), F(2, 3)))
        partial = w.score_runoff(0, rows, [1, None, 0])
        full = [w.score_runoff(0, rows, [1, bit, 0]) for bit in (0, 1)]
        for field in ("independent", "alternative"):
            self.assertEqual(getattr(partial, field).exact,
                             sum(getattr(x, field).exact for x in full))
        with self.assertRaises(ValueError):
            w.score_runoff(0, rows, [1, None, None])

    def test_replay(self):
        cz = list(w.runoff_days())
        ch = list(w.ballot_days(swiss.load()))
        self.assertEqual((len(cz), sum(d.n for d in cz)), (11, 283))
        self.assertEqual((len(ch), sum(d.n for d in ch)), (42, 111))
        for d, earlier in zip(cz, counts.replay(w.czech.load()), strict=True):
            self.assertEqual(d.independent.count, earlier.forecast.independent.mass[earlier.observed])
            self.assertEqual(d.alternative.count, earlier.forecast.shared.mass[earlier.observed])
        for rows, expected in ((cz, (-0.028185, 0.004796, -0.023389)),
                               (ch, (0.014136, -0.002850, 0.011286))):
            self.assertEqual(tuple(round(x, 6) for x in w.average(rows)), expected)
            for d in rows:
                a, b, joint = d.change()
                self.assertAlmostEqual(a + b, joint, places=14)
        self.assertEqual(sum(d.change()[2] < 0 for d in ch), 22)
        self.assertEqual(sum(d.n == 1 for d in ch), 7)

    def test_chart(self):
        from pathlib import Path
        from xml.etree import ElementTree
        path = Path(__file__).resolve().parents[1] / "docs" / "winners.svg"
        svg = w.chart(list(w.runoff_days()), list(w.ballot_days(swiss.load())))
        self.assertEqual(svg + "\n", path.read_text(encoding="utf-8"))
        root = ElementTree.fromstring(svg)
        self.assertEqual(len(root.findall(".//{*}rect")), 7)
        self.assertIn("0.004796", svg)
        self.assertIn("-0.002850", svg)

    def test_reject_invalid(self):
        with self.assertRaises(ValueError):
            w.components((F(1, 2),) * 6, (0,) * 6)
        for q, y in (((), ()), ((F(1),), (0,)), ((0.5,), (1,)),
                     ((F(1, 2),), (True,)), ((F(1, 2),), (0, 1))):
            with self.assertRaises(ValueError):
                w.independent(q, y)
        with self.assertRaises(ValueError):
            w.update({(0, 0, 0): 1}, (0, 0, 0))
        with self.assertRaises(ValueError):
            w.Mass(F(1, 2), F(1, 3))
