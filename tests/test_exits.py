"""Held NO observations. Check the information set, amounts and conditional floors."""

import json
import unittest
from decimal import Decimal as D

from research.exits import Book, UNIT, load, read_book, recheck, settlement_stress, value
from research.rebuild_exits import snapshot, trigger


def ask(t, p, n, best=None):
    a = p if best is None else best
    return [
        (t, 0, "price_change", "SELL", p, n, 10, a),
        (t, 1, "price_change", "BUY", 1000 - p, n, 1000 - a, 990),
    ]


class HeldTests(unittest.TestCase):
    def test_matching_levels_are_absolute_and_never_counted_twice(self):
        ticks = ask(5, 25, 9000) + ask(10, 25, 4000) + ask(14, 23, 1000)
        book = snapshot(ticks, 14, True)
        self.assertEqual(book.levels, ((23, 1000, 14), (25, 4000, 10)))
        self.assertIsNone(book.walk(14, True, 25, top_only=True))
        self.assertIsNone(book.walk(14, True, 24))
        # Each tranche pays its own fee.
        cash = sum(
            q * (p + D(".05") * p * (1 - p))
            for p, q in [(D(".023"), 10), (D(".025"), 40)]
        )
        self.assertAlmostEqual(book.walk(14, True, 25), float((50 - cash) * 2))
        self.assertIsNotNone(book.walk(1010, True, 25))
        self.assertIsNone(book.walk(1011, True, 25))

    def test_clear_conflict_and_disappearing_old_level(self):
        ticks = ask(5, 25, 9000) + ask(10, 23, 1000)
        for reset in [
            ask(11, 25, 0, 23),
            ask(11, 25, 4000, 23)[:1] + ask(11, 25, 5000, 23)[1:],
            [(11, 0, "book", None, None, None, None, None)],
            ask(11, 26, 2000),
            ask(11, 26, 1000)[:1],
        ]:
            book = snapshot(ticks + reset + ask(12, 23, 1000), 12, True)
            self.assertIsNone(book.walk(12, True, 25))
        self.assertEqual(
            snapshot(ticks + ask(13, 25, 0, 23), 12, True), snapshot(ticks, 12, True)
        )

    def test_top_missing_and_sale_limit(self):
        self.assertIsNone(Book(1, 40, 70, ((30, 5000, 1),)).walk(1, False, 30))
        b = Book(20, 80, 85, ((80, 4000, 20), (70, 1000, 19)))
        self.assertIsNotNone(b.walk(30, False, 70))
        self.assertIsNone(b.walk(30, False, 71))
        self.assertIsNone(Book(1, 40, 70, ((40, 5000, -1),)).walk(1, False, 30))

    def test_return_to_a_recent_level_and_one_millisecond_cutoff(self):
        # The update at 25 was visible behind a better ask. It can later become best.
        rows = ask(10, 25, 5000, 23) + ask(15, 23, 0, 25)
        book = snapshot(rows, 15, True)
        self.assertEqual(book.levels, ((25, 5000, 10),))
        self.assertIsNotNone(book.walk(1010, True, 25, top_only=True))
        self.assertIsNone(book.walk(1011, True, 25, top_only=True))

    def test_batch_all_updates_and_expire_sizes_before_selecting(self):
        buy = ask(0, 110, 5000)
        sell = [
            (10, 0, "price_change", "BUY", 860, 5000, 860, 920),
            (10, 1, "price_change", "SELL", 140, 5000, 80, 140),
        ]
        self.assertEqual(trigger(sell, buy), 10)
        self.assertEqual(trigger(sell, buy + ask(10, 150, 5000)), -1)
        self.assertEqual(trigger(sell, ask(1011, 110, 5000)), -1)

    def test_fee_and_conditional_minimum(self):
        for p in (2, 25, 333, 917, 990):
            x = D(p) / 1000
            for buy in (False, True):
                # A wins, B wins, neither. Subtract a common cash cost of acquiring B.
                states = [
                    int(not a) + int(not b) - x for a, b in [(1, 0), (0, 1), (0, 0)]
                ]
                floor = min(states) if buy else x
                net = floor - D(".05") * x * (1 - x)
                self.assertEqual(value(p, buy), net * UNIT * 1000)

    def test_no_credit_for_corrupt_depth_or_out_of_range_clock(self):
        for value0 in [
            [8, 10, 20, [[20, -1, 8]]],
            [8, 10, 20, [[20, 5000, 9]]],
            [8, 10, 20, [[20, 40, 8], [20, 50, 7]]],
            [8, 20, 10, []],
            [9, 10, 20, []],
        ]:
            with self.assertRaises(ValueError):
                read_book(json.dumps(value0), 8, True)
        for delay, age in [(1, 1000), (0, 2001), (-1, 1), (0, -1)]:
            with self.assertRaises(ValueError):
                recheck({}, delay, age)

    def test_observed_counts_and_price_reversal(self):
        paths = load()
        self.assertEqual((len(paths), len({k[0] for k in paths})), (67, 41))
        self.assertEqual(
            sum(p[0][1].ask + p[0][2].ask > 1000 for p in paths.values()), 60
        )
        for delay, age, top, expected in [
            (0, 1000, False, 67),
            (250, 1000, True, 43),
            (250, 1000, False, 52),
            (500, 1000, False, 47),
            (1000, 1000, False, 15),
            (1000, 2000, False, 51),
        ]:
            n = sum(None not in recheck(p, delay, age, top) for p in paths.values())
            self.assertEqual(n, expected)
        pair = paths["colorado-governor-democratic-primary-winner", "B"]
        sale, cover = recheck(pair, 0)
        self.assertAlmostEqual(cover - sale, 1.0335)
        sale, cover = recheck(pair, 250)
        self.assertAlmostEqual(cover - sale, -0.4138)
        values = [recheck(p, 250) for p in paths.values()]
        changes = [b - s for s, b in values if s is not None and b is not None]
        self.assertEqual(sum(d > 0 for d in changes), 51)
        self.assertAlmostEqual(sum(changes) * 0.5, 28.1419014405, places=8)
        _, mi = recheck(paths["mi-13-democratic-primary-winner", "B"], 250)
        self.assertAlmostEqual((sum(changes) - mi) * 0.5, -20.61, places=2)

class SettlementTests(unittest.TestCase):
    def test_missed_sale_preserves_the_old_no(self):
        # Holding A NO, we pay $49 for B NO. B winning makes selling
        # unsuccessfully worth $50, while the completed pair nets $1.
        routes = {("race", "A"): (None, 2)}
        self.assertEqual(settlement_stress(routes), (1, 1, -49))
        self.assertEqual(settlement_stress({("race", "A"): (None, None)}), (0, 0, 0))
        self.assertEqual(settlement_stress({("race", "B"): (90, None)}), (-45, -45, -45))
        self.assertEqual(settlement_stress({("race", "B"): (90, 92)}), (1, 1, 1))

    def test_unfilled_positions_share_one_winner_only_within_a_race(self):
        # Both cover orders miss. Selling the two positions would raise $45.
        same = {("first", "A"): (40, None), ("first", "B"): (50, None)}
        self.assertEqual(settlement_stress(same), (-45, 5, 5))
        different = {("first", "A"): (40, None), ("second", "B"): (50, None)}
        self.assertEqual(settlement_stress(different), (-45, -45, -45))
        swapped = {(e, "A" if h == "B" else "B"): v for (e, h), v in same.items()}
        self.assertEqual(settlement_stress(same), settlement_stress(swapped))

    def test_same_result_stress_on_all_published_cases(self):
        paths = load()
        for delay, expected in [
            (0, (44.65, 44.65, 44.65)),
            (250, (86.65, 86.65, -213.35)),
            (500, (-6.46, -6.46, -206.46)),
            (1000, (-594.56, -194.56, -744.56)),
        ]:
            routes = {k: recheck(v, delay) for k, v in paths.items()}
            self.assertEqual(tuple(round(x, 2) for x in settlement_stress(routes)), expected)
        sell, cover = recheck(paths["mi-07-democratic-primary-winner", "A"], 250)
        self.assertIsNone(sell)
        self.assertAlmostEqual(cover * 0.5, 1.0702067)
