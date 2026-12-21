"""Replay the exact certificate and attack its assumptions on small instances."""

import unittest
from fractions import Fraction as F
from itertools import product

from research import czech
from research.precision import Report, reports
from research.rank_bound import ceiling, comparisons, intervals
from research.rank_flow import maximize
from research.ranks import audit, certificate, weights, witness


class FlowTests(unittest.TestCase):
    def test_cycles_and_disconnected_components(self):
        for n in range(1, 8):
            pairs = list(product(range(n), repeat=2))
            for k in range(23):
                gains = [(i * i + k * (i + 3)) % 11 - 5 for i in range(n)]
                links = [(i, j) for i, j in pairs if i != j and (i + 5*j + k) % 7 == 0]
                costs = [(i, j, (i + 2*j + k) % 4) for i, j in pairs if i < j]

                def value(bits):
                    gain = sum(t for b, t in zip(bits, gains) if b)
                    return gain - sum(c for i, j, c in costs if bits[i] != bits[j])

                exact = max(value(bits) for bits in product((0, 1), repeat=n)
                            if all(bits[i] <= bits[j] for i, j in links))
                best, chosen = maximize(gains, links, costs)
                self.assertEqual(value(chosen), exact)
                self.assertEqual(best, exact)
                self.assertTrue(all(chosen[i] <= chosen[j] for i, j in links))

    def test_bad_cost(self):
        for v in (-1, 0.5):
            with self.assertRaises(ValueError):
                maximize([1, -1], [], [(0, 1, v)])


class RankingTests(unittest.TestCase):
    def test_clip_to_winner(self):
        self.assertEqual(intervals(Report(1, 50, 50, 1)), ((100, 101), (100, 101)))
        self.assertEqual(intervals(Report(1, 100, 50, 0)), ((199, 200), (99, 100)))
        for a, b, z in ((49, 51, 1), (50, 49, 1), (52, None, 0)):
            with self.assertRaises(ValueError):
                intervals(Report(1, a, b, z))

    def test_order_and_void(self):
        past = [Report(i, 70, 50, 1) for i in range(4)]
        cards = past + [Report(4, 70, 49, 0), Report(4, 70, None, None, "void"),
                        Report(4, 70, 51, 1)]
        edges = comparisons(cards, 2)
        self.assertEqual(edges, [(4, 5), (5, 6)])
        self.assertEqual(ceiling(cards, [], 1, {})[0], F(1, 3))
        value, signs = ceiling(cards, edges, 1, {})
        self.assertEqual(value, 0)
        path = witness(cards, edges, signs)
        self.assertIsNone(path[5].won)
        self.assertEqual(czech.annual(czech.replay(path))[0].change, value)
        cards[4], cards[6] = cards[6], cards[4]
        self.assertEqual(edges, comparisons(cards, 2))
        self.assertEqual(ceiling(cards, edges, 1, {})[0], F(1, 3))

    def test_one_threshold_per_history(self):
        past = [Report(i, 70, 50, 1) for i in range(4)]
        cards = past + [Report(4, 69, 49, 0), Report(4, 70, 51, 1)]
        self.assertEqual(ceiling(cards, [], 1, {})[0], 0)
        with self.assertRaises(ValueError):
            witness(cards, [], {(0, 4): False, (0, 5): True})

    def test_positive_and_negative_slack_multipliers(self):
        cards = [Report(i, 70, 50, 1) for i in range(4)] + [Report(4, 70, 51, 1)]
        # Any signed weights still give an upper bound. The exact maximum
        # is attained at q=1/6 and h=5/6, including the tie convention.
        for change in product((-1, 0, 1), repeat=4):
            prices = {(i, 4): x for i, x in enumerate(change)}
            bound, _ = ceiling(cards, [], 11, prices)
            self.assertGreaterEqual(bound, F(2, 3))
        with self.assertRaises(ValueError):
            ceiling(cards, [], 1, {(4, 4): 2})

    def test_duplicate_evidence(self):
        with self.assertRaises(ValueError):
            weights([("full", "1", "2", "3")] * 2, "full")


class FullReplay(unittest.TestCase):
    def test_unchanged_public_order(self):
        cards, = reports(czech.load(), 100)
        self.assertEqual(len(cards), 439)
        self.assertEqual([len(comparisons(cards, k)) for k in (0, 8, 9, None)],
                         [0, 87, 96, 113])
        self.assertTrue(set(comparisons(cards, 8)) < set(comparisons(cards, 9)))

    def test_bad_cap_and_short_history(self):
        cards = [Report(i, 70, 50, 1) for i in range(4)]
        for cap in (-1, True, 2.1):
            with self.assertRaises(ValueError):
                comparisons(cards, cap)
        with self.assertRaises(ValueError):
            ceiling(cards, [], 1, {})

    def test_tight_scores(self):
        from pathlib import Path
        from xml.etree import ElementTree
        from research.rank_chart import chart

        data = certificate()
        self.assertEqual([len(weights(data, case)) for case in ("full", "nine", "eight")],
                         [518, 514, 494])
        cases = list(audit(czech.load(), data))
        svg = chart(cases)
        self.assertEqual(svg, (Path(__file__).resolve().parents[1] /
                               "docs" / "ranks.svg").read_text(encoding="utf-8"))
        self.assertEqual(len(ElementTree.fromstring(svg).findall(".//{*}circle")), 3)
        self.assertEqual(cases, [
            ("full", 113, F(-1590574557558506918145523, 4507598977916351885568000000)),
            ("nine", 96, F(-5694439584036324310867, 26672183301280188672000000)),
            ("eight", 87, F(135356535076292581688477, 4507598977916351885568000000))
        ])
