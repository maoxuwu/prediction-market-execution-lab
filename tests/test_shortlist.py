from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from research import rebuild_shortlist as rebuild, shortlist as study

U = 1_000_000


def quote(book, k, bid, ask, t=900, quantity=10):
    b, a = bid * 10_000, ask * 10_000
    book[k, t, 1] = (b, a, 20 * U, quantity * U)
    book[k, t, 0] = (U - a, U - b, quantity * U, 20 * U)


class ShortlistTests(unittest.TestCase):
    def test_two_equal_leaders_are_unique_as_a_set(self):
        book = {}
        for k in (1, 2):
            quote(book, k, 30, 40)
        quote(book, 3, 20, 31)
        ranked, warning, flag = rebuild.shortlist(book, [3, 2, 1], 900)
        self.assertEqual(([r[1] for r in ranked[:2]], warning, flag), ([2, 1], 0, "ranked"))
        quote(book, 3, 30, 40)
        self.assertEqual(rebuild.shortlist(book, [1, 2, 3], 900)[2], "tie")

    def test_mirror_disagreement_excludes_name_and_can_flag_the_basket(self):
        book = {}
        quote(book, 1, 60, 65)
        quote(book, 2, 30, 34)
        quote(book, 3, 10, 15)
        book[1, 900, 0] = (350000, 450000, 10 * U, 20 * U)
        ranked, warning, _ = rebuild.shortlist(book, [1, 2, 3], 900)
        self.assertEqual(([r[1] for r in ranked], warning), ([2, 3], 1))
        book[1, 900, 0] = (350000, 850000, 10 * U, 20 * U)
        self.assertEqual(rebuild.shortlist(book, [1, 2, 3], 900)[1], 0)

    def test_eligibility_cannot_drop_a_leader_to_fit_the_order(self):
        book = {}
        for k, ask in enumerate((55, 44, 11), 1):
            quote(book, k, ask - 1, ask)
        self.assertEqual(rebuild.intents({1: [1, 2, 3]}, book)[0], [])  # fees
        quote(book, 1, 45, 50, quantity=9)
        self.assertEqual(rebuild.intents({1: [1, 2, 3]}, book)[0], [])  # size
        quote(book, 1, 45, 50)
        quote(book, 2, 6, 9)
        quote(book, 3, 4, 8)
        self.assertEqual(rebuild.intents({1: [1, 2, 3]}, book)[0], [])  # $1 per leg

    def test_no_legs_can_pass_while_yes_legs_fail(self):
        book = {}
        quote(book, 1, 55, 58)
        quote(book, 2, 49, 54)
        orders, counts = rebuild.intents({1: [1, 2]}, book)
        self.assertEqual((len(orders), counts["two_no"]), (0, 1))

    def test_three_outcomes_and_an_independent_recheck(self):
        book = {}
        for k, ask in enumerate((51, 43, 13), 1):
            quote(book, k, ask - 1, ask)
        orders, _ = rebuild.intents({1: [1, 2, 3]}, book)
        def result(winners):
            return next(rebuild.attach("day", orders, book, winners))
        miss = result({1: 0, 2: 0, 3: 1})
        self.assertEqual((miss.pnl, miss.recheck), (Decimal("-9.598"), "missing"))
        quote(book, 1, 49, 52, t=960)
        quote(book, 2, 40, 41, t=960)
        win = result({1: 0, 2: 1, 3: 0})
        self.assertEqual((win.pnl, win.recheck), (Decimal("0.402"), "one"))
        self.assertEqual(result({1: 1, 2: 1, 3: 0}).pnl, Decimal("10.402"))
        with self.assertRaises(ValueError):
            result({1: 0, 2: None, 3: 1})

    def test_skip_and_wait_use_different_prices(self):
        def row(t, cost, won, flag):
            return study.Basket("a", 3, t, 3, Decimal(cost), won, flag, "both")
        groups = study.scenarios([row(1200, "9", 0, 0), row(900, "6", 1, 1)])
        self.assertEqual([study.totals(v)[4] for v in groups.values()], [4, 0, -9, -5])

    def test_same_race_repeated_is_different_from_equal_race_weighting(self):
        gains = [study.Basket("a", 1, 900, 3, Decimal(4), 1, 0, "both"),
                 study.Basket("a", 2, 900, 3, Decimal(3), 0, 0, "both"),
                 study.Basket("a", 2, 1200, 3, Decimal(6), 0, 0, "both")]
        self.assertEqual(study.weighting(gains), (Decimal("1.5"), Decimal("0.75"), -1))

    def test_reject_invalid_cost_or_duplicate_timestamp(self):
        header = study.DATA.read_text().splitlines()[0] + "\n"
        line = "a,1,900,4,5,1,0,both\n"
        with TemporaryDirectory() as d:
            path = Path(d) / "test.csv"
            for bad in (line + line, line.replace(",5,", ",NaN,"), line.replace(",5,", ",10,")):
                path.write_text(header + bad)
                with self.assertRaises(ValueError):
                    study.read(path)

    def test_public_panel(self):
        rows = study.read()
        self.assertEqual((len(rows), len(study.first(rows))), (55, 10))
        self.assertEqual(study.totals(rows)[3:], (-270, Decimal("-192.4363824"), 29, 22, 3, 1))
        self.assertEqual(study.totals(study.first(rows))[4], Decimal("2.7996688"))
