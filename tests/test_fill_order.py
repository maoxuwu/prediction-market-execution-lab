"""Check the group definition separately from the aggregate counts."""
import csv
from pathlib import Path
import tempfile
import unittest

from research.fill_order import DATA, Leg, load, price_level, summarize
from research.rebuild_fill_order import passive


def bid(order, index, summary=5, second=0):
    return Leg(second, 1 + second, index, summary, "yes", "buy", order, 1_000_000, 400_000)


def buy(legs, grouping="match"):
    return summarize("2026-06-21", legs, grouping)[0]


class Positions(unittest.TestCase):
    def test_second_can_move_the_last_order_to_an_earlier_position(self):
        # Two separate matches at 40 cents in the same block. B trades again.
        tape = [bid("A", 1), bid("B", 2), bid("C", 6, 7), bid("B", 1, second=20)]
        r = buy(reversed(tape))
        self.assertEqual((r.orders, r.alone, r.earlier, r.last), (3, 1, 1, 1))
        self.assertEqual((r.paired_groups, r.paired_last_11_900, r.earlier_11_900), (1, 1, 0))
        coarse = buy(tape, "second")
        self.assertEqual((coarse.earlier, coarse.last, coarse.earlier_11_900), (2, 1, 1))

    def test_use_last_leg_of_first_second_only(self):
        legs = [bid("A", 1), bid("B", 2), bid("B", 7, 9), bid("C", 8, 9),
                bid("B", 2, second=42)]
        r = buy(legs)
        self.assertEqual((r.orders, r.earlier, r.last, r.earlier_41_900), (3, 2, 1, 1))
        # B takes its label from the second match. A no longer has a paired last.
        self.assertEqual((r.paired_groups, r.paired_earlier, r.paired_earlier_11_900), (1, 1, 1))

    def test_last_order_already_active_before_this_group(self):
        legs = [bid("B", 1), bid("A", 2, second=1), bid("B", 3, second=1)]
        r = buy(legs)
        self.assertEqual((r.alone, r.earlier, r.last, r.paired_groups), (1, 1, 0, 0))

    def test_endpoints_and_the_early_counterexample(self):
        for d in (1, 2, 3, 10, 11, 40, 41, 900, 901):
            with self.subTest(d):
                r = buy([bid("A", 1), bid("B", 2), bid("A", 3, second=d)])
                self.assertEqual((r.earlier_1_2, r.earlier_3_900, r.earlier_11_900, r.earlier_41_900),
                                 (d <= 2, 3 <= d <= 900, 11 <= d <= 900, 41 <= d <= 900))
        r = buy([bid("A", 1, second=85499), bid("B", 2, second=85499),
                 bid("C", 1, second=85500), bid("B", 2, second=86399)])
        self.assertEqual((r.orders, r.last_11_900), (2, 1))

    def test_multiple_legs_do_not_create_companions_or_extra_hits(self):
        self.assertEqual(buy([bid("A", 1), bid("A", 2)]).alone, 1)
        r = buy([bid("A", 1), bid("B", 2), bid("A", 3),
                 bid("A", 1, second=11), bid("A", 2, second=12)])
        self.assertEqual((r.paired_groups, r.paired_last_11_900, r.paired_earlier_11_900), (1, 1, 0))

    def test_side_token_and_price(self):
        for change in (dict(side="sell"), dict(token="no"), dict(cash=401_000)):
            rows = summarize("2026-06-21", [bid("A", 1), bid("B", 2)._replace(**change)])
            self.assertEqual(sum(r.alone for r in rows), 2)
        self.assertEqual(price_level(400_001, 1_000_000), (400, True))
        self.assertEqual(buy([bid("A", 1), bid("B", 2)._replace(cash=400_002)]).off_grid, 2)
        with self.assertRaises(ValueError):
            price_level(0, 1)

    def test_duplicate_and_inconsistent_logs(self):
        for other in (bid("A", 1), bid("A", 2)._replace(token="no"),
                      bid("B", 2)._replace(second=1)):
            with self.assertRaises(ValueError):
                buy([bid("A", 1), other])


class Reconstruct(unittest.TestCase):
    def test_mixed_direct_and_complementary_fills(self):
        # Incoming seller sells 5 YES. Two YES bought for 0.8,
        # three NO sold for 1.8, giving 0.8 + (3 - 1.8) = 2.0.
        first = (9, 3, 2, "m", "yes", "buy", "A", 2_000_000, 800_000, False, True)
        other = (9, 3, 6, "m", "no", "sell", "B", 3_000_000, 1_800_000, False, True)
        end = (9, 3, 8, "m", "yes", "sell", "C", 5_000_000, 2_000_000, True, True)
        legs = list(passive([first, other, end]))
        self.assertEqual([(x.order, x.summary) for x in legs], [("A", 8), ("B", 8)])
        for bad in ([first], [first, end], [first, first], [first, other, end[:8] + (2_000_002, True, True)],
                    [first, other, end[:5] + ("buy",) + end[6:]]):
            with self.assertRaises(ValueError):
                list(passive(bad))

    def test_aggregate_and_incomplete_table(self):
        rows = [r for r in load() if r.grouping == "match" and r.side == "buy"]
        self.assertEqual([sum(getattr(r, name) for r in rows) for name in
                          ("orders", "earlier", "earlier_1_2", "earlier_3_900",
                           "paired_groups", "paired_earlier", "paired_last_11_900")],
                         [30348, 12412, 21, 0, 5349, 11927, 544])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "partial.csv"
            with DATA.open(newline="", encoding="utf-8") as f:
                cells = list(csv.reader(f))
            for edit in (cells[:-1], cells + cells[1:2], cells[:1] + [cells[1][:3] + ["0"] + cells[1][4:]] + cells[2:]):
                with path.open("w", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerows(edit)
                with self.assertRaises(ValueError):
                    load(path)
