import json
import unittest
from decimal import Decimal as D

from research import italy as case


class Referendum(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(case.INPUT.read_text(encoding="utf8"))

    def test_paired_trades_count_once(self):
        levels = case.ladder(self.data)
        self.assertEqual((self.data["legs"], len(levels)), (37, 15))
        total = sum(x.shares for x in levels)
        cash = sum(x.shares * (1000 - x.no_mills) for x in levels) / 1000
        self.assertEqual(total, D("12873.516665"))
        self.assertLess(abs(cash - D(223)), D(".000002"))
        self.assertLess(cash / total, D(".02"))
        self.assertEqual(sum(x.shares for x in levels if x.no_mills < 980), D("1577.756665"))
        self.assertEqual(sum(abs(x.reduction - x.shares) for x in levels), D(".003335"))
        last = levels[-1]
        self.assertEqual((last.no_buy, last.yes_sell), (200, D("933.926665")))
        self.assertEqual(last.reduction + D(self.data["residual"]), D("1788.70"))

    def test_immediate_price_and_no_crossing_at_arrival(self):
        first = self.data["releases"][1]
        prior = case.probability(first["regional"], first["needed"])
        ceiling = 1 - case.cost(first["arrival_no_ask"])
        self.assertEqual(ceiling, D(".00864324"))
        self.assertEqual(ceiling - prior, D(".0036095784"))
        self.assertLess(ceiling, case.GUARD)
        # A move to the limit disqualifies a passive arrival. No repricing.
        self.data["releases"].pop()
        first["arrival_no_ask"] = 973
        self.assertIsNone(case.first_window(self.data, "regional", 1))

    def test_bad_aggregation_fails(self):
        for col, val in [(0, 1000), (0, 0), (1, "-2"), (2, "NaN"), (3, "99999")]:
            data = json.loads(case.INPUT.read_text(encoding="utf8"))
            data["levels"][0][col] = val
            with self.assertRaises(ValueError):
                case.ladder(data)
        self.data["levels"].append(self.data["levels"][-1])
        with self.assertRaises(ValueError):
            case.ladder(self.data)

    def test_only_touch_on_cent_grid(self):
        x = case.first_window(self.data, "regional", 10)
        self.assertEqual(x, case.Opportunity(970, D("1133.926665"), 0, 0))
        self.assertEqual(x, case.first_window(self.data, "simple", 10))

    def test_rate_changes_the_price_ceiling(self):
        self.assertEqual(case.bid(D(0), 999, 1, D(0)), 979)
        self.assertEqual(case.bid(D(0), 973, 1, D(0)), 963)
        self.assertIsNone(case.bid(D(".7"), 999, 10))
        self.assertEqual(case.bid(D(".00787364"), 997, 1), 970)
        self.assertEqual(case.bid(D(".007873639"), 997, 1), 971)
        self.assertEqual(case.bid(D(".0050336616"), 990, 1, D(0)), 974)

    def test_fine_grid_and_controls(self):
        for model, tick in [("regional", 973), ("simple", 976), ("mid", 969), ("lag", 914)]:
            x = case.first_window(self.data, model, 1)
            self.assertEqual(x.quote, tick)
            self.assertEqual(x.through, D("1377.756665") if tick > 970 else 0)
            self.assertEqual(x.direct_through, 400 if tick > 970 else 0)
        self.assertEqual(case.first_window(self.data, "regional", 1, sd=0.1).through, 0)

    def test_two_releases_cannot_claim_the_same_sweep(self):
        # Exactly at expiry the first order is out. It still blocked the second.
        for life in [60, 582]:
            self.assertIsNone(case.first_window(self.data, "regional", 1, ttl=life))
        self.assertEqual(case.first_window(self.data, "regional", 1, ttl=583).quote, 973)
        # If the first price were unavailable, two rules would quote identically.
        del self.data["releases"][1]["no_bid"]
        self.assertEqual(case.first_window(self.data, "regional", 1).quote, 978)
        self.assertEqual(case.first_window(self.data, "simple", 1).quote, 978)
        self.assertEqual(case.first_window(self.data, "mid", 1).quote, 972)

    def test_ordering_and_bad_probabilities(self):
        self.data["releases"].reverse()
        with self.assertRaises(ValueError):
            case.first_window(self.data, "regional", 1)
        with self.assertRaises(ValueError):
            case.instant("2026-03-23T15:00:00")
        for p in [D("NaN"), D("-.01"), D("1.01")]:
            with self.assertRaises(ValueError):
                case.bid(p, 990, 1)
        for step in [0, True, 5]:
            with self.assertRaises(ValueError):
                case.bid(D(".45"), 990, step)

    def test_remaining_votes_and_loss_selection(self):
        self.assertEqual(case.probability(0.5, 0.5), D(".5"))
        self.assertEqual(case.probability(0.4, 1.01), 0)
        self.assertEqual(case.probability(0.4, -0.01), 1)
        with self.assertRaises(ValueError):
            case.probability(0.4, 0.5, 0)
        report = self.data["releases"][1]
        p = case.probability(report["regional"], report["needed"])
        self.assertEqual(p, D(".0050336616"))
        k = case.cost(973)
        self.assertEqual(5 * (1 - k), D(".12974580"))
        self.assertEqual(5 * k, D("4.87025420"))
        for margin in [case.GUARD, D(0)]:
            ratio = case.critical_ratio(p, 1 - k - margin)
            self.assertLess(abs(1 - k - case.loss_given_fill(p, ratio) - margin), D("1e-20"))
        self.assertLess(case.loss_given_fill(p, D("5")), 1 - k)
        self.assertGreater(case.loss_given_fill(p, D("6")), 1 - k)
        with self.assertRaises(ValueError):
            case.loss_given_fill(p, D(0))


if __name__ == "__main__":
    unittest.main()
