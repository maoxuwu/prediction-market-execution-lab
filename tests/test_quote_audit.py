import csv
import unittest
from collections import Counter, defaultdict
from itertools import product
from random import Random

from research import quote_audit as audit


class QuoteTests(unittest.TestCase):
    def test_day_totals_recover_original_observations(self):
        expected = defaultdict(Counter)
        with audit.DATA.with_name("thin_bids.csv").open(encoding="utf-8") as src:
            for row in csv.DictReader(src):
                a = expected[row["day"]]
                a["pairs"] += int(row["paired"]) - int(row["tied"])
                for side in ("thin", "thick"):
                    for field in ("at", "lower"):
                        a[side, field] += int(row[f"{side}_{field}"])
        actual = defaultdict(Counter)
        for day, _, pair, count in audit.load():
            a = actual[day]
            a["pairs"] += count
            for side, value in zip(("thin", "thick"), pair):
                a[side, "at"] += count * (value > 0)
                a[side, "lower"] += count * (value == 2)
        self.assertEqual(actual, expected)
        self.assertEqual(sum(c["pairs"] for c in actual.values()), 7398)

    def test_quantity_conflict_does_not_change_price_verdict(self):
        states = "agree no_price other_price no_size one_size other_size".split()
        rows = [("day", key, (1, 2), 1) for key in states]
        self.assertEqual([x.total() for x in audit.split(rows, False)], [4, 1, 1])
        self.assertEqual([x.total() for x in audit.split(rows, True)], [1, 3, 2])

    def test_extremes_against_all_subsets(self):
        rng = Random(182)
        states = list(product(range(3), repeat=2))
        for _ in range(32):
            fixed = Counter([(2, 1), *rng.choices(states, k=6)])
            optional = rng.choices(states, k=6)
            for metric in ("at", "joint", "conditional"):
                gaps = []
                for mask in product([False, True], repeat=len(optional)):
                    added = Counter(x for x, keep in zip(optional, mask) if keep)
                    a, b = audit.rates(fixed + added, metric)
                    gaps.append(a - b)
                self.assertEqual(audit.bounds(fixed, Counter(optional), metric), (min(gaps), max(gaps)))

    def test_empty_conditioning_event(self):
        with self.assertRaises(ValueError):
            audit.bounds(Counter({(0, 2): 5}), Counter(), "conditional")


if __name__ == "__main__":
    unittest.main()
