"""Cross-check a learning forecast against complete, equally likely assignments."""

from datetime import date
from fractions import Fraction as F
from itertools import combinations, product
from math import comb, prod
from pathlib import Path
import unittest

from research import reshuffle as r
from research.reshuffle_chart import chart


def named(day):
    """Keep duplicates. Each subset of individual winners has unit mass."""
    groups = [i for i, n in enumerate(day.sizes) for _ in range(n)]
    for subset in combinations(range(len(groups)), sum(day.wins)):
        yield tuple(sum(groups[j] == i for j in subset) for i in range(len(day.sizes)))


def loss(training, days, assignment, refit):
    history = list(training)
    total = F()
    for row, changed in zip(days, assignment, strict=True):
        score = F()
        for i, n in enumerate(row.sizes):
            if n:
                past = [F(d.wins[i], d.sizes[i]) for d in history if d.sizes[i]]
                p = (1 + sum(past, F())) / (2 + len(past))
                score += r.swiss.brier_sum(p, n, changed[i])
        total += score / sum(row.sizes)
        history.append(r.Day(row.sizes, changed) if refit else row)
    return total / len(days)


class SmallReplays(unittest.TestCase):
    def exhaustive(self, training, days):
        instance = r.prepare(training, days)
        original = loss(training, days, [d.wins for d in days], True)
        for refit in (True, False):
            scores = [loss(training, days, v, refit)
                      for v in product(*(named(d) for d in days))]
            exact = r.Tail(sum(s < original for s in scores), scores.count(original), len(scores))
            self.assertEqual(exact, r.count(instance, refit=refit))

    def test_seven_days(self):
        days = r.toy(r.OBSERVED)
        self.exhaustive([], days)
        instance = r.prepare([], days)
        self.assertEqual(r.count(instance), r.Tail(2, 2, 128))
        self.assertEqual(r.count(instance, refit=False), r.Tail(12, 2, 128))
        self.assertEqual(r.probabilities(r.OBSERVED)[2], F(3, 4))
        self.assertEqual(r.probabilities(r.REORDERED)[2], F(1, 2))
        self.assertEqual(r.example_loss(r.OBSERVED), F(901349, 4939200))
        self.assertLess(r.example_loss(r.REORDERED, frozen=True), r.example_loss(r.OBSERVED))
        self.assertGreater(r.example_loss(r.REORDERED), r.example_loss(r.OBSERVED))

    def test_shortest_change_at_five_percent(self):
        for n in range(1, 8):
            flips = []
            for letters in product("AB", repeat=n):
                path = "".join(letters)
                instance = r.prepare([], r.toy(path))
                refit = r.count(instance).fraction <= F(1, 20)
                frozen = r.count(instance, refit=False).fraction <= F(1, 20)
                if refit != frozen:
                    flips.append(path)
            self.assertEqual(flips, [] if n < 7 else ["AAAAAAB", "AAAAABA", "BBBBBAB", "BBBBBBA"])

    def test_named_assignments_with_absent_groups_and_unequal_sizes(self):
        training = [r.Day((2, 0, 1), (1, 0, 0))]
        days = [r.Day((0, 3, 0), (0, 1, 0)), r.Day((1, 1, 1), (0, 1, 1)),
                r.Day((2, 0, 1), (2, 0, 0)), r.Day((1, 1, 2), (1, 0, 1)),
                r.Day((1, 0, 2), (0, 0, 0))]
        self.exhaustive(training, days)
        self.assertEqual(r.prepare(training, days).assignments, 3 * 3 * 3 * 6)
        self.assertEqual(r.prepare(training, days).constant, 3)

    def test_deterministic_group_totals_preserve_multiplicity(self):
        days = [r.Day((3, 0), (1, 0)), r.Day((2, 1), (2, 1)), r.Day((0, 4), (0, 2))]
        self.exhaustive([], days)
        self.assertEqual(r.count(r.prepare([], days)), r.Tail(0, 18, 18))

    def test_bad_counts_calendar_and_choice(self):
        for n, y in [((0,), (0,)), ((1,), (2,)), ((1,), (0, 1)), ((1,), (True,))]:
            with self.assertRaises(ValueError):
                r.Day(n, y)
        with self.assertRaises(ValueError):
            r.prepare([], [])
        with self.assertRaises(ValueError):
            r.prepare([], r.toy("A")).loss([-1])
        with self.assertRaises(ValueError):
            r.prepare(r.toy("A"), [r.Day((1,), (1,))])

    def test_maturity_and_grouping(self):
        def cell(day, yes):
            return r.swiss.Cell(date(2010, 1, day), "optional", "yes", "middle", 1, yes, 0)

        with self.assertRaises(ValueError):
            r.voting_days([cell(1, 0), cell(8, 1)])
        train, test = r.voting_days([cell(9, 0), cell(1, 1), cell(1, 0)])
        self.assertFalse(train)
        self.assertEqual(test[0], r.Day((0, 2, 0), (0, 1, 0)))
        self.assertEqual(len(test), 2)


class VotingDays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = r.swiss.load()
        cls.training, cls.test = r.voting_days(cls.cells)
        cls.panel = r.prepare(cls.training, cls.test)

    def test_independent_replay(self):
        panel = self.panel
        self.assertEqual((len(self.training), len(self.test), len(panel.weights)), (73, 42, 21))
        original = F(panel.loss([0] * len(panel.weights)), panel.denominator)
        self.assertEqual(original, r.swiss.mean(r.swiss.replay(self.cells), "form"))
        self.assertEqual(panel.assignments, prod(comb(sum(d.sizes), sum(d.wins)) for d in self.test))
        self.assertEqual(prod(map(len, panel.weights)), 42_467_328)

    def test_interactions_on_entire_calendar(self):
        panel = self.panel
        for refit in (True, False):
            u, v = r.effects(panel, refit)
            base = panel.loss([0] * len(u))
            for trial in range(12):
                choices = [(trial * (i + 3) + trial // (1 + i)) % len(g)
                           for i, g in enumerate(panel.weights)]
                predicted = sum(row[a] for row, a in zip(u, choices))
                predicted += sum(m[choices[i]][choices[j]] for (i, j), m in v.items())
                outcomes = [values[([0] + choices)[i]] for i, values, _ in panel.stages]
                actual = loss(self.training, self.test, outcomes, refit)
                self.assertEqual(actual, F(base + predicted, panel.denominator))

    def test_exact_tails(self):
        total = 3_869_835_264_000
        self.assertEqual(r.count(self.panel), r.Tail(69_080_064, 2_304, total))
        self.assertEqual(r.count(self.panel, refit=False), r.Tail(75_756_448, 2_304, total))

    def test_reader_materials(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        self.assertEqual((docs / "reshuffle.svg").read_text(encoding="utf-8"), chart() + "\n")
        article = (docs / "reshuffle.md").read_text(encoding="utf-8")
        for path, frozen in [(r.OBSERVED, False), (r.REORDERED, False), (r.REORDERED, True)]:
            self.assertIn(f"{float(r.example_loss(path, frozen=frozen)):.6f}", article)
        for value in (69_080_064, 75_756_448, self.panel.assignments):
            self.assertIn(f"{value:,}", article)
