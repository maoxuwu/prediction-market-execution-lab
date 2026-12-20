"""Independent checks of timing, projection, decomposition and missing records."""

import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from research import czech as c
from research import rebuild_czech as b
from research.czech_chart import chart


class Projection(unittest.TestCase):
    def setUp(self):
        # Candidate 7 leads among three in round one. Candidate 3 wins the runoff.
        self.votes = {3: (35, 55, "2.KOLO", "ZVOLEN"),
                      7: (45, 45, "2.KOLO", "NEZVOLEN"),
                      5: (20, 0, "NEZVOLEN", "NEZVOLEN")}
        self.totals = {1: (3, 3, 100), 2: (3, 3, 100)}

    def test_identity_and_the_two_denominators(self):
        race = b.district(2008, 1, self.votes, self.totals)
        self.assertEqual(race.lead, F(45, 80))
        self.assertEqual(race.threshold, F(1, 2) + F(45, 80) - F(45, 100))
        self.assertEqual(race.won, 0)
        self.assertEqual(b.district(2006, 59, self.votes, self.totals).note, "disputed")
        self.assertIsNone(b.district(2016, 4, self.votes, self.totals).won)

    def test_bad_pair_and_missing_station(self):
        votes = dict(self.votes)
        votes[3] = (35, 0, "2.KOLO", "NEZVOLEN")
        votes[5] = (20, 55, "NEZVOLEN", "ZVOLEN")
        with self.assertRaises(ValueError):
            b.district(2008, 1, votes, self.totals)
        incomplete = {1: (3, 2, 100), 2: (3, 2, 100)}
        with self.assertRaises(ValueError):
            b.district(2008, 1, self.votes, incomplete)
        self.assertEqual(b.district(1998, 28, self.votes, incomplete).note, "partial")
        with self.assertRaises(ValueError):
            b.district(1998, 28, self.votes, self.totals)

    def test_direct_vs_tied_runner_up(self):
        votes = {1: (60, 0, "ZVOLEN", "NEZVOLEN"),
                 2: (20, 0, "NEZVOLEN", "NEZVOLEN"),
                 3: (20, 0, "NEZVOLEN", "NEZVOLEN")}
        self.assertIsNone(b.district(2010, 1, votes, {1: (2, 2, 100)}))
        votes[1] = (40, 0, "2.KOLO", "NEZVOLEN")
        with self.assertRaises(ValueError):
            b.district(2010, 1, votes, {1: (2, 2, 80)})

    def test_duplicate_xml_and_lossy_rounding(self):
        root = ET.Element(b.NS + "OBVOD")
        for _ in range(2):
            ET.SubElement(root, b.NS + "KANDIDAT", PORADOVE_CISLO="7", HLASY_1KOLO="1",
                          ZVOLEN_1KOLO="NEZVOLEN")
        with self.assertRaises(ValueError):
            b.candidate_votes(root)
        near = c.Race(1, F(2, 3), F(2, 3) + F(1, 10**9))
        with self.assertRaises(ValueError):
            b.encode([near])

    def test_tied_or_impossible_shares(self):
        for x, cut in ((F(1, 2), F(1, 3)), (F(1), F(2, 3)), (F(3, 4), F(3, 4)),
                       (F(9, 10), F(1, 10)), (F(3, 4), None)):
            with self.assertRaises(ValueError):
                c.Race(1, x, cut)


class Forecasts(unittest.TestCase):
    def test_count_once_per_election_and_half_tie(self):
        x = F(2, 3)
        old = [c.History((x,), 0), c.History((F(3, 4),) * 8, 8),
               c.History((F(1, 3),), 1), c.History((F(3, 4),), 1)]
        with self.assertRaises(ValueError):
            c.forecast(old[:3], x)
        self.assertEqual(c.forecast(old, x), F(5, 12))
        self.assertEqual(c.forecast(old), F(4, 6))

    def test_same_election_cannot_train_on_itself(self):
        past = [c.Race(y, F(3, 5), F(7, 10)) for y in (1, 4, 6, 10)]
        win = c.Race(11, F(7, 10), F(3, 5))
        lose = replace(win, threshold=F(4, 5))
        target = c.Race(11, F(2, 3), F(3, 5))
        future = replace(target, year=14)

        def estimates(new):
            rows = c.replay([new, future, target, *reversed(past)])
            return [(p.q, p.h) for p in rows]

        a, d = estimates(win), estimates(lose)
        self.assertEqual(a[:2], d[:2])
        self.assertNotEqual(a[2][0], d[2][0])
        self.assertNotEqual(a[2][1], d[2][1])
        void = replace(win, threshold=None, note="void")
        self.assertEqual(estimates(void)[-1], estimates_without(past, target, future))

    def test_upper_bound_with_optional_rows_and_ties(self):
        x = F(3, 4)
        good = c.Race(1, x, F(5, 8))
        bad = c.Race(1, x, F(7, 8))
        menu = [None, good, bad, c.Race(1, F(4, 5), x), c.Race(1, F(2, 3), x)]
        baseline = [[good], [good, bad], [bad], [bad]]
        target = [replace(good, year=5), replace(bad, year=5)]
        histories = [c.history(group, int(i == 1)) for i, group in enumerate(baseline)]
        bound = c.upper_change(histories, target, 2)
        for old, a, d in product(menu, repeat=3):
            rows = [replace(r, year=i) for i, group in enumerate(baseline, 1) for r in group]
            if old:
                rows.append(replace(old, year=2))
            rows.extend(replace(r, year=5) for r in (a, d) if r)
            score, = c.annual(c.replay(rows + target))
            self.assertLessEqual(score.change, bound)

    def test_equal_years_different_sizes(self):
        rows = [c.Prediction(1, F(2, 3), F(1), F(1, 2), 1)] * 3
        rows += [c.Prediction(2, F(2, 3), F(1), F(1, 2), 0)]
        scores = c.annual(rows)
        self.assertEqual(c.mean(r.change for r in scores), F(1, 4))


def estimates_without(past, target, future):
    last = c.replay([*past, target, future])[-1]
    return last.q, last.h


class Reproduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = c.load()
        cls.predictions = c.replay(cls.rows)
        cls.scores = c.annual(cls.predictions)

    def test_totals_and_losses(self):
        self.assertEqual(len(self.predictions), 284)
        self.assertEqual(sum(s.n for s in self.scores), 283)
        self.assertEqual(sum(s.q_mean < s.rate for s in self.scores), 11)
        self.assertEqual(sum(s.change < 0 for s in self.scores), 7)
        for name, expected in (("loss_q", .159594608019), ("loss_h", .176256914555),
                               ("q_mean", .653494650948), ("rate", .798471192108),
                               ("level", .007080626), ("within", -.023742932)):
            self.assertAlmostEqual(float(c.mean(getattr(r, name) for r in self.scores)), expected, 9)

    def test_different_sources_of_improvement(self):
        years = {r.year: r for r in self.scores}
        for year, level, within in ((2010, .01519, -.03696), (2018, -.00572, .00417)):
            r = years[year]
            self.assertLess(r.change, 0)
            self.assertAlmostEqual(float(r.level), level, 5)
            self.assertAlmostEqual(float(r.within), within, 5)

    def test_stress_and_refits(self):
        def loss(**options):
            return c.mean(s.change for s in c.annual(c.replay(self.rows, **options)))

        self.assertAlmostEqual(float(loss(drop_disputed=True)), -.017067940480, 11)
        self.assertAlmostEqual(float(loss(omit=2006)), -.014982895, 9)
        self.assertAlmostEqual(float(loss(include_partial=True)), -.016157703, 9)
        bounds = c.stress(self.rows)
        self.assertAlmostEqual(float(c.mean(bounds)), -.007418486816, 11)
        self.assertLess(max(c.mean(bounds[:5]), c.mean(bounds[5:])), 0)
        for i in range(11):
            self.assertLess(c.mean(bounds[:i] + bounds[i+1:]), 0)

    def test_chart_and_data_reproduction(self):
        svg = Path(__file__).resolve().parents[1] / "docs" / "czech.svg"
        self.assertEqual(svg.read_bytes(), (chart(self.scores) + "\n").encode())
        self.assertEqual(b.encode(self.rows), c.DATA.read_bytes())
        self.assertEqual(len(b.SOURCES), 15)


if __name__ == "__main__":
    unittest.main()
