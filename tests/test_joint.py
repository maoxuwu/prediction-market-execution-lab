"""Rebuild the individual outcome probabilities and every deletion by subtraction."""

from collections import defaultdict
from dataclasses import replace
from datetime import date
from fractions import Fraction as F
from itertools import combinations, product
from math import comb, fsum, log
from pathlib import Path
import unittest
from xml.etree import ElementTree

from research import joint as j
from research.joint_chart import chart


def individual(probabilities, coefficients):
    """List probabilities for every labelled pattern conditional on each fair sign."""
    out = {}
    for mask in product((0, 1), repeat=len(probabilities)):
        weight = F(0)
        for sign in (-1, 1):
            value = F(1, 2)
            for outcome, x, c in zip(mask, probabilities, coefficients, strict=True):
                success = x + sign * c * min(x, 1-x)
                value *= success if outcome else 1-success
            weight += value
        out[mask] = weight
    return out


def contributions(cells):
    # Key each historical fraction by its day. Never call the production day grouper.
    raw = defaultdict(lambda: [[0, 0], [0, 0]])
    for cell in cells:
        k = int(cell.form == "initiative")
        raw[cell.day][k][0] += cell.proposals
        raw[cell.day][k][1] += cell.proposals - cell.adopted if k else cell.adopted
    history = [{}, {}]
    by_day = {}
    for day, group in sorted(raw.items()):
        sizes = [m for m, hits in group]
        if day.year >= 2010 and min(sizes):
            by_day[day] = (sizes, all(n == h for n, h in group),
                           [(1 + sum(v.values()), 2 + len(v)) for v in history])
        for h, (n, hits) in zip(history, group):
            if n:
                h[day] = F(hits, n)
    return history, by_day


def rescore(history, by_day, drop, refit):
    sq, logs = [], []
    for day, (sizes, hit, base) in by_day.items():
        if day in drop:
            continue
        p = []
        for (num, den), rows in zip(base, history):
            if refit:
                for missing in drop:
                    if missing < day:
                        num -= rows[missing]
                        den -= 1
            p.append(num / den)
        # Only the even powers of the hidden sign survive the average.
        e = [F(1)]
        for q, n, c in zip(p, sizes, (F(1, 32), F(5, 8))):
            shift = c*min(q, 1-q)
            for _ in range(n):
                e = [a*q + b*shift for a, b in zip(e + [0], [0] + e)]
        first, second = e[0], sum(e[::2])
        sq.append((second-first)*(2*hit-first-second))
        logs.append(log(float(second if hit else 1-second))
                    - log(float(first if hit else 1-first)))
    return sum(sq) / len(sq), fsum(logs) / len(logs)


class Intersections(unittest.TestCase):
    def test_negative_pattern(self):
        p, q, h = j.example()
        self.assertTrue(0 < h < q < p < 1)
        self.assertTrue(2*p-1 <= q <= p and 3*p-2 <= h <= p)
        values = j.masses(p, q, h)
        self.assertEqual(sum(comb(3, k)*v for k, v in enumerate(values)), 1)
        self.assertEqual(values[1], F(-91, 2048))
        self.assertEqual(2*q-p, F(49, 64))
        self.assertEqual(min(j.masses(p, q, 2*q-p)), 0)
        self.assertEqual(min(j.masses(p, q, q)), 0)

    def test_common_weights(self):
        for i, w in product(range(17), repeat=2):
            p, t = F(i, 16), F(w, 16)
            q = p**2 + t*(p - p**2)
            h = p**3 + t*(p - p**3)
            for k, mass in enumerate(j.masses(p, q, h)):
                expected = (1-t)*p**k*(1-p)**(3-k)
                expected += t*((1-p)*(k == 0) + p*(k == 3))
                self.assertEqual(mass, expected)

    def test_every_subset(self):
        p = (F(7, 8), F(7, 8), F(2, 5), F(1, 3))
        c = (F(1, 32), F(1, 32), F(5, 8), F(1))
        states = individual(p, c)
        self.assertEqual(sum(states.values()), 1)
        self.assertGreaterEqual(min(states.values()), 0)
        for k in range(1, 5):
            for ids in combinations(range(4), k):
                wanted = sum(w for bits, w in states.items() if all(bits[i] for i in ids))
                self.assertEqual(j.together((1, p[i], c[i]) for i in ids), wanted)
        self.assertEqual(j.together([(1, F(0), F(1))]), 0)

    def test_validation(self):
        for bad in ([], [(0, 1, 1)], [(1, -1, 0)], [(1, F(1, 2), 2)]):
            with self.assertRaises(ValueError):
                j.together(bad)
        with self.assertRaises(ValueError):
            j.score([])
        with self.assertRaises(ValueError):
            j.masses(-1, 0, 0)


class DailyForecasts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = j.swiss.load()
        cls.rows = j.replay(cls.inputs)
        cls.history, cls.mixed = contributions(cls.inputs)
        cls.runs = {k: list(j.stress(cls.inputs, cls.rows, k)) for k in (1, 2)}

    def test_all_scores(self):
        result = j.score(self.rows)
        self.assertEqual([r.day for r in self.rows], list(self.mixed))
        self.assertEqual((result.count, sum(r.hit for r in self.rows)), (23, 12))
        self.assertAlmostEqual(float(result.brier), .0010823527686621, places=14)
        self.assertAlmostEqual(result.log_gain, .0021764465483639, places=14)
        for n, group in self.runs.items():
            self.assertEqual([r[0] for r in group], list(combinations(self.mixed, n)))
            for dropped, fixed, refit in group:
                for i, r in enumerate((fixed, refit)):
                    x, y = rescore(self.history, self.mixed, dropped, bool(i))
                    self.assertEqual(r.count, 23-n)
                    self.assertEqual(r.brier, x)
                    self.assertAlmostEqual(r.log_gain, y, places=13)
                    self.assertEqual(r.better, x > 0 and y > 0)

    def test_reversals(self):
        specific = [date(2016, 2, 28), date(2016, 6, 5), date(2024, 6, 9)]
        self.assertTrue(all(r.hit for r in self.rows if r.day in specific))
        for i in (1, 2):
            self.assertTrue(all(pair[i].better for pair in self.runs[1]))
            failed = [pair for pair in self.runs[2] if not pair[i].better]
            self.assertEqual([pair[0] for pair in failed], list(combinations(specific, 2)))
            self.assertTrue(all(row[i].brier < 0 and row[i].log_gain < 0 for row in failed))

    def test_no_same_day_update(self):
        for k, row in enumerate(self.rows):
            changed = [replace(c, adopted=c.proposals - c.adopted, popular_only=0)
                       if c.day >= row.day else c for c in self.inputs]
            new = j.replay(changed)
            self.assertEqual(new[:k], self.rows[:k])
            self.assertEqual(new[k].independent, row.independent)
            self.assertEqual(new[k].shared, row.shared)

    def test_figure(self):
        picture = chart(j.score(self.rows), self.runs[2])
        doc = Path(__file__).resolve().parents[1] / "docs" / "joint.svg"
        self.assertEqual(picture + "\n", doc.read_text(encoding="utf-8"))
        root = ElementTree.fromstring(picture)
        dots = root.findall(".//{http://www.w3.org/2000/svg}circle")
        self.assertEqual(len(dots), 253)
        self.assertEqual(sum(float(d.attrib["cx"]) < 143 for d in dots), 3)
        self.assertEqual(sum(float(d.attrib["cy"]) > 517 for d in dots), 3)
