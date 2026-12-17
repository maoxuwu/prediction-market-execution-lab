import unittest
from fractions import Fraction
from itertools import product

from research import quiet


class QuietTests(unittest.TestCase):
    def test_search_stops_at_base_and_never_looks_past_it(self):
        self.assertEqual(quiet.find_control({9}, 10, 5, 3), 9)
        self.assertEqual(quiet.find_control({9, 10, 11}, 10, 5, 3), 9)
        self.assertEqual(quiet.find_control({6, 10}, 10, 5, 3), 10)
        self.assertIsNone(quiet.find_control({3, 6, 9}, 10, 5, 3))

    def test_finite_probability_by_enumeration(self):
        p = Fraction(1, 4)
        for length in range(1, 5):
            for extra in range(5):
                n = length + extra + 1
                available = hit = 0
                for seq in product((0, 1), repeat=n):
                    mass = p ** sum(seq) * (1 - p) ** (n - sum(seq))
                    active = {i for i, bit in enumerate(seq) if bit}
                    j = quiet.find_control(active, n - 1, length, length)
                    if j is None:
                        continue
                    available += mass
                    hit += mass * seq[j]
                    if j < n - 1:
                        self.assertEqual(seq[j], 1)
                self.assertEqual(quiet.iid_risk(p, length, extra), (available, hit / available))

    def test_no_backtracking(self):
        self.assertEqual(quiet.iid_risk(Fraction(1, 2), 3, 0), (Fraction(1, 8), Fraction(1, 2)))
        self.assertEqual(quiet.iid_risk(0, 5, 3), (1, 0))
        with self.assertRaises(ValueError):
            quiet.find_control(set(), 5, 1, 3)
        with self.assertRaises(ValueError):
            quiet.iid_risk(1, 5, 2)

    def test_bucket_boundaries_and_multiplicity(self):
        # D = 900. Two occupied five-second slots form one occupied ten-second bucket.
        a = quiet.measure([154, 155, 180, 181])
        self.assertEqual(a["back"], 1)
        self.assertEqual((a["back_now"], a["back_base"], a["back_chosen"]), (1, 0, 1))
        self.assertEqual(quiet.measure([170])["fixed"], 53)
        self.assertEqual(quiet.measure([169])["fixed"], 54)
        self.assertEqual(quiet.measure([])["fixed"], 54)

    def test_all_dates(self):
        z = quiet.study()
        self.assertEqual(z["checks"], 153306)
        self.assertEqual((z["fixed"], z["back"], z["missing"]), (151946, 566, 0))
        self.assertEqual((z["fixed_now"], z["fixed_chosen"]), (95, 66))
        self.assertEqual((z["back_now"], z["back_base"], z["back_chosen"]), (28, 46, 566))


if __name__ == "__main__":
    unittest.main()
