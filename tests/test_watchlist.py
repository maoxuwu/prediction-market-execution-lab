import unittest
from fractions import Fraction
from itertools import combinations, product

from research import watchlist as w


class WatchlistTests(unittest.TestCase):
    def test_tie_ranges_and_means_against_all_best_subsets(self):
        labels = [1, 0, 1, 0, 1]
        for scores in product(range(3), repeat=len(labels)):
            for k in range(6):
                top = sorted(scores, reverse=True)[:k]
                outcomes = [sum(labels[i] for i in subset)
                            for subset in combinations(range(5), k)
                            if sorted((scores[i] for i in subset), reverse=True) == top]
                p = w.allocation(scores, [1] * 5, k)
                self.assertEqual(sum(p), k)
                self.assertEqual(sum(a * y for a, y in zip(p, labels)),
                                 Fraction(sum(outcomes), len(outcomes)))
                self.assertEqual(w.tie_range(p, [1] * 5, labels), (min(outcomes), max(outcomes)))

    def test_compressed_tie_and_reordering(self):
        rows = [(0, -1, True, False), (1, -1, True, False), (2, 20, False, True)]
        first = w.score(rows, [2, 1, 1], [0, 1, 1], 2)
        other = w.score(rows[::-1], [1, 1, 2], [1, 1, 0], 2)
        self.assertEqual(first, other)
        self.assertEqual(first["peer"], Fraction(2, 3))
        self.assertEqual(first["own"], Fraction(4, 3))
        self.assertEqual(first["gained"], Fraction(1, 3))
        self.assertEqual(first["lost"], 1)
        self.assertEqual((first["peer_min"], first["peer_max"]), (0, 1))

    def test_cutoff_and_complete_history(self):
        series = [(1, 2, (10,)), (1, 1, (9, 20)), (2, 1, (21,)), (3, 5, ())]
        # Bin 10 counts, bin 20 does not. A future change must not change a rank.
        expected = [(1, 9, True, False), (2, -1, False, False), (3, -1, False, True)]
        self.assertEqual(w.candidates(series, 20), expected)
        prefix = [(r, n, tuple(i for i in s if i < 20)) for r, n, s in series]
        self.assertEqual(w.candidates(prefix, 20), expected)
        self.assertEqual(w.candidates(series, 19), expected[1:])
        self.assertEqual(w.candidates([(1, 2, (18,)), (2, 3, (19,))], 20), [])

    def test_capacity_and_bad_input(self):
        self.assertEqual(w.allocation([0], [2], 10), [1])
        self.assertEqual(w.allocation([], [], 10), [])
        for args in (([1], [], 1), ([1], [0], 1), ([], [], -1), ([1], [1], True)):
            with self.assertRaises(ValueError):
                w.allocation(*args)
        with self.assertRaises(ValueError):
            w.study(lag=7)

    def test_common_denominator_and_deletions(self):
        daily = w.study()
        for k, days in daily.items():
            r = w.total(days)
            self.assertEqual((r["checks"], r["eligible"], r["hits"], r["seats"]),
                             (378, 96704, 88, 378 * k))
            self.assertEqual((r["flagged"], r["flagged_hits"]), (6986, 15))
            self.assertEqual(r["peer"] - r["own"], r["gained"] - r["lost"])
        one = w.total(daily[1])
        self.assertGreater(one["peer_min"], one["own_max"])
        ten = w.total(daily[10])
        self.assertEqual((ten["own"], ten["peer"]), (Fraction(194, 3), 39))
        self.assertEqual((ten["changed"], ten["gained"], ten["lost"]), (212, 3, Fraction(86, 3)))
        self.assertEqual(ten["hits_unseen"], 0)
        self.assertLess(ten["peer_max"], ten["own_min"])
        for day in daily[10].values():
            self.assertLess(ten["peer"] - day["peer"], ten["own"] - day["own"])

    def test_aged_screen_changes_the_risk_set(self):
        for lag, eligible, hits, single in [
            (10, 96724, 95, (Fraction(101, 6), 19)),
            (60, 96695, 111, (20, 18)),
        ]:
            daily = w.study(lag, (1, 10))
            one, ten = w.total(daily[1]), w.total(daily[10])
            for r in (one, ten):
                self.assertEqual((r["eligible"], r["hits"]), (eligible, hits))
            self.assertEqual((one["own"], one["peer"]), single)
            self.assertLess(ten["peer_max"], ten["own_min"])
            if lag == 60:
                self.assertEqual(one["peer_max"], one["own_min"])
