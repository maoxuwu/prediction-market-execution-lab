"""The queue and cash checks run without DuckDB, a network or raw exchange files."""

import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from research.cent_bids import FIRST, UNIT, Replay, Token, load, replay
from research.rebuild_cent_bids import aggregate, allocate, write


class IncomingFlow(unittest.TestCase):
    def test_one_seller_walks_five_levels(self):
        # YES-equivalent proceeds in microdollars, quantities in microshares.
        parts = [
            (20 * UNIT, 2 * UNIT),
            (100 * UNIT, 5 * UNIT),
            (1000 * UNIT, 30 * UNIT),
            (1000 * UNIT, 20 * UNIT),
            (9_413_160_000, 94_131_600),
        ]
        self.assertEqual(sum(c for _, c in parts), 151_131_600)
        for bid, front, expected in [
            (1, False, 0),
            (1, True, 9_413_160_000),
            (2, False, 9_413_160_000),
            (2, True, 10_413_160_000),
        ]:
            self.assertEqual(allocate(parts, False, bid, front), expected)

    def test_complementary_purchase_conserves_cash_per_order(self):
        # $41.845221 at 99 cents buys 42.2679 shares. At 98 cents it buys more.
        self.assertEqual(allocate([(42_267_900, 422_679)], True, 2, False), 42_699_205)
        # Round after grouping the legs of this buyer, never pool unrelated buyers.
        self.assertEqual(allocate([(100, 1)] * 49, True, 2, False), 4950)
        self.assertEqual(allocate([(100, 1)], True, 2, False) * 49, 4949)

    def test_price_tolerance_is_symmetric(self):
        parts = [(UNIT, cash) for cash in (9_998, 9_999, 10_000, 10_001, 10_002)]
        self.assertEqual(allocate(parts, False, 1, False), UNIT)
        self.assertEqual(allocate(parts, False, 1, True), 4 * UNIT)

    def test_two_bundles_in_one_transaction(self):
        # A resting sale of NO supplies equivalent YES pressure, but is not a YES purchase.
        # The second summary is a BUY YES. Its passive match is a BUY NO.
        matches = [
            (7, "tx", 2, 3, 0, False, False, UNIT, 990_000, 60),
            (7, "tx", 2, 5, 1, False, True, UNIT, 10_000, 60),
            (7, "tx", 2, 7, 0, True, False, UNIT, 10_000, 60),
            (7, "tx", 2, 8, 1, True, True, UNIT, 990_000, 60),
        ]
        tokens = [(7, 0), (7, 1)]
        totals = aggregate(matches, tokens)
        self.assertEqual(totals[7, 1], [0, 0, 0, UNIT, UNIT, UNIT, 0])
        self.assertEqual(totals[7, 0], [1, UNIT, 0, UNIT, 1_010_204, 1_010_204, 0])
        for broken in (
            matches[:-1],
            matches[1:],
            matches[:2] * 2,
            [matches[0], (*matches[1][:-2], 10_002, 60)],
            [matches[0], (*matches[1][:4], 0, *matches[1][5:])],
        ):
            with self.assertRaises(ValueError):
                aggregate(broken, tokens)

    def test_first_print_cannot_fill_a_later_bid(self):
        # Touching 2c is not a trigger. All quantities are one share.
        def match(block, sec, cash, token=1):
            return [
                (7, str(block), block, i, token, not summary, summary, UNIT, cash, sec)
                for i, summary in enumerate((False, True))
            ]

        tape = (
            match(1, 0, 20_000)
            + match(2, 11, 10_000)
            + match(3, 40, 10_000)
            + match(4, 41, 10_000)
            + match(5, 42, 10_000, 0)
        )
        tokens = [(7, 0), (7, 1)]
        counts = aggregate(tape, tokens)
        self.assertEqual(counts[7, 1][4:], [3 * UNIT, 4 * UNIT, UNIT])
        self.assertEqual(counts[7, 0][-1], 0)
        with self.assertRaises(ValueError):
            aggregate(tape + match(6, 12, 10_000), tokens)
        with self.assertRaises(ValueError):
            aggregate(tape + match(5, 80, 10_000), tokens)


class CandidateOrders(unittest.TestCase):
    def test_budget_is_per_token_and_idle_cash_stays_idle(self):
        t = Token(FIRST, "toy", 1, 1, 1, 1, 0, 0, 0, 0, 60 * UNIT, 70 * UNIT, 0)
        loss = replace(t, yes=0, pays=0, back2=3 * UNIT)
        idle = replace(t, contract=2, back2=0)
        unknown = replace(t, event="other", yes=0, pays=0, eligible=-1)
        rows = [loss, idle, t, unknown]
        # Fifty shares win, three lose. No draw on the idle token to buy ten more.
        result = replay(rows, 2, front=False, screen=True)
        self.assertEqual(result, Replay(3, 2, 1, 53 * UNIT, 50 * UNIT, 4894 * UNIT))
        self.assertEqual(replay(rows[::-1], 2, front=False, screen=True), result)
        self.assertEqual(replay(rows, 2, front=False, screen=False).net, 4794 * UNIT)
        self.assertEqual(
            replay(rows, 2, front=False, screen=True, budget_cents=0), Replay(0, 0, 0, 0, 0, 0)
        )
        for price, budget in ((True, 20), (3, 20), (1, -1), (2, 1.5)):
            with self.assertRaises(ValueError):
                replay(rows, price, front=False, screen=True, budget_cents=budget)

    def test_panel_rejects_bad_labels_gaps_duplicates_and_inconsistent_capacities(self):
        rows = load()[:4]
        t = rows[0]
        with TemporaryDirectory() as tmp:
            for i, bad in enumerate(
                [
                    [],
                    rows[:-1],
                    rows + [t],
                    [replace(t, pays=rows[1].pays), *rows[1:]],
                    [replace(t, front2=-1), *rows[1:]],
                    [replace(t, after30=t.back2 + 1), *rows[1:]],
                    [replace(t, legs=1, bought=t.front1 + UNIT), *rows[1:]],
                    [replace(t, eligible=-1), *rows[1:]],
                ]
            ):
                dest = Path(tmp) / f"{i}.csv"
                write(bad, dest)
                with self.assertRaises(ValueError):
                    load(dest)
            with self.assertRaises(FileExistsError):
                write(rows, dest)

    def test_observed_purchases_and_later_dates(self):
        panel = load()
        first = [t for t in panel if t.day == FIRST]
        later = [t for t in panel if t.day != FIRST]
        self.assertEqual((len(first), len(later)), (388, 136))
        self.assertEqual(sum(t.legs for t in first), 830)
        delayed = replay(first, 2, front=False, screen=True, wait_30s=True)
        self.assertEqual(delayed, Replay(178, 27, 0, 1350 * UNIT, 0, -2700 * UNIT))
        with self.assertRaises(ValueError):
            replay(first, 2, front=True, screen=True, wait_30s=True)
        self.assertEqual(sum(t.bought for t in first), 2_787_653_870_600)
        self.assertEqual(
            sorted(t.bought for t in first if t.pays and t.bought), [42_267_900, 9_413_160_000]
        )
        self.assertEqual(sum(t.pays for t in later if t.eligible == 1), 67)
        self.assertEqual(
            replay(later, 2, front=False, screen=True, wait_30s=True),
            Replay(92, 21, 0, 1_001_020_407, 0, -2_002_040_814),
        )
        self.assertEqual(sum(t.bought for t in later if t.pays), 0)
        self.assertEqual(
            replay(later, 2, front=False, screen=True),
            Replay(92, 22, 0, 1_016_110_407, 0, -2_032_220_814),
        )
        self.assertEqual(replay(later, 1, front=False, screen=True).net, -2000 * UNIT)
