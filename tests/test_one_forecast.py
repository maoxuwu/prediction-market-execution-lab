"""Independent event sets, counterexamples and certificates for the three-vote game."""

from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path
from xml.etree import ElementTree
import unittest

from research import one_forecast as f
from research.one_forecast_chart import draw


ROOT = Path(__file__).resolve().parents[1]
LABELS = (0, 1, 2)


def observed(y, question):
    if question == -1:
        return (y,)
    return tuple(i for i in LABELS if (i == question) == (y == question))


def brute_force(policy, n):
    maxima = []
    for question in (-1, 0, 1, 2):
        ratios = []
        for word in product(LABELS, repeat=n):
            for model in f.PANEL:
                value = F(1)
                for index, y in enumerate(word):
                    group = observed(y, question)
                    x = policy[word[:index]]
                    value *= sum(model[j] for j in group) / sum(x[j] for j in group)
                ratios.append(value)
        maxima.append(max(ratios))
    return tuple(maxima)


class ThreeVotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = f.repeat_probability()
        cls.tree = f.four_scores(cls.t)
        cls.joint = f.joint_policy()
        cls.flat = dict.fromkeys(f.HISTORIES, f.UNIFORM)

    def test_likelihood_of_a_miss(self):
        self.assertEqual(f.cell(f.PANEL[0], f.ADOPT, f.GAP), F(4, 5))
        self.assertEqual(f.cell(f.PANEL[0], f.GAP, f.GAP), F(1, 5))

    def test_midpoint_changes_the_maximum(self):
        q = f.PANEL[-1]
        self.assertEqual(q, tuple((u + v) / 2 for u, v in zip(*f.PANEL[1:3])))
        self.assertEqual([prod(row) for row in f.PANEL[:3]], [F(4, 125)] * 3)
        self.assertEqual(f.best_reference((0, 1, 2), f.JOINT), F(9, 250))

    def test_no_reference_switching(self):
        switched = prod(max(row[i] for row in f.PANEL) for i in LABELS)
        self.assertLess(f.best_reference(LABELS, f.JOINT), switched)

    def test_first_two_horizons(self):
        for n, optimum in ((1, F(6, 5)), (2, F(36, 25))):
            total = sum(f.best_reference(w, f.JOINT) for w in product(LABELS, repeat=n))
            self.assertEqual(total, optimum)
            self.assertEqual(max(brute_force(self.flat, n)), optimum)

    def test_exact_three_way_values(self):
        self.assertEqual(len(f.WORDS), 27)
        self.assertEqual({f.ratio(self.joint, w, f.JOINT) for w in f.WORDS}, {F(39, 25)})
        self.assertEqual(sum(f.best_reference(w, f.JOINT) for w in f.WORDS), F(39, 25))

    def test_repeated_adoption_exposes_the_binary_gap(self):
        word = (0, 0, 0)
        forecasts = [self.joint[word[:j]][1] for j in LABELS]
        self.assertEqual(forecasts, [F(1, 3), F(41, 130), F(1, 3)])
        self.assertEqual(f.ratio(self.joint, word, f.GAP), F(3744, 2225))

    def test_both_branches(self):
        self.assertEqual(len(self.tree), 13)
        self.assertEqual(self.tree[()], f.UNIFORM)
        self.assertEqual(self.tree[0, 1], (F(16, 41), F(16, 41), F(9, 41)))
        self.assertEqual(self.tree[0, 1], self.tree[1, 0])
        self.assertGreater(self.tree[0, 0][2], self.tree[0, 1][2])

    def test_single_pool_per_history(self):
        for tree in (self.tree, self.joint, self.flat):
            for row in tree.values():
                weights = [2 - 5 * p for p in row]
                self.assertGreaterEqual(min(weights), 0)
                self.assertEqual(sum(weights), 1)
                vertices = [f.PANEL[i] for i in (2, 0, 1)]
                self.assertEqual(row, tuple(sum(w * p for w, p in zip(weights, col))
                                            for col in zip(*vertices)))

    def test_all_paths_and_questions(self):
        for tree in (self.tree, self.flat, self.joint):
            self.assertEqual(brute_force(tree, 3), f.maxima(tree))

    def test_weights_put_a_lower_bound_on_the_answer(self):
        cases = list(f.challenge(self.t))
        self.assertEqual(len(cases), 30)
        self.assertTrue(all(w > 0 for _, _, w in cases))
        low, high = f.certificate(self.t)
        self.assertEqual(high, max(brute_force(self.tree, 3)))
        self.assertLessEqual(low, high)
        self.assertLess(high - low, F(1, 10**21))
        self.assertLess(F(1604290046, 10**9), low)
        self.assertLess(high, F(1604290047, 10**9))

    def test_refinement(self):
        low, high = f.certificate(f.repeat_probability(10))
        a, b = f.certificate(self.t)
        self.assertLess(low, a)
        self.assertLess(b, high)

    def test_bad_inputs(self):
        for bad in (0, True, 7, 8.0):
            with self.assertRaises(ValueError):
                f.repeat_probability(bad)
        for bad in (F(1, 3), F(2, 5), 0.38):
            with self.assertRaises(ValueError):
                f.four_scores(bad)
        with self.assertRaises(ValueError):
            f.maxima({})
        for row in ((F(3, 5), F(1, 5), F(1, 5)), (F(1, 4),) * 3):
            with self.assertRaises(ValueError):
                f.maxima({**self.tree, (): row})

    def test_published_table(self):
        doc = (ROOT / "docs" / "one-forecast.md").read_text(encoding="utf-8")
        labels = ("Equal thirds every time", "Optimized for the three-way outcome",
                  "Optimized for all four scores")
        for label, tree in zip(labels, (self.flat, self.joint, self.tree)):
            scores = brute_force(tree, 3)
            expected = [f"{float(x):.6f}" for x in (scores[0], max(scores))]
            row, = [line for line in doc.splitlines() if line.startswith("| " + label + " |")]
            self.assertEqual([x.strip(" *") for x in row.split("|")[2:4]], expected)

    def test_figure_is_generated_from_the_probabilities(self):
        svg = (ROOT / "docs" / "one-forecast.svg").read_text(encoding="utf-8")
        self.assertEqual(draw(self.tree), svg)
        root = ElementTree.fromstring(svg)
        bars = [r for r in root.findall(".//{*}rect") if r.get("height") == "56"]
        self.assertEqual(len(bars), 12)
        for j, history in enumerate(((), (0,), (0, 0), (0, 1))):
            row = bars[3 * j:3 * j + 3]
            for bar, p in zip(row, self.tree[history]):
                self.assertAlmostEqual(float(bar.get("width")), float(p * 726), delta=0.001)
            self.assertAlmostEqual(sum(float(b.get("width")) for b in row), 726, delta=0.002)
