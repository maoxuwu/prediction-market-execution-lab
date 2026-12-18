import unittest
from decimal import Decimal as D
from unittest.mock import patch

from research import runoff as run
from research import runoff_interval as rr

YES = ("A", "YES")
NO = ("A", "NO")


def panel(*quotes):
    decisions = {t: {} for t in run.TIMES}
    arrivals = {}
    for t, key, ask in quotes:
        cut = (t - 1) * 1000
        decisions[t][key] = run.Quote(ask - 100, ask, cut - 1, cut - 100)
        arrivals[t, key] = ((ask, D(50)),)
    return decisions, arrivals


class ProbabilityIntervals(unittest.TestCase):
    def test_missing_and_exactly_on_the_edge(self):
        self.assertEqual(rr.interval([], *panel(), D(0)), (0, rr.TICKS))
        # At either boundary one edge is exactly 2 cents, so both orders skip.
        quotes, fills = panel((0, YES, 8300), (0, NO, 1400))
        self.assertEqual(rr.interval([], quotes, fills, D(0)),
                         (840_000_000_000, 850_000_000_000))
        with self.assertRaises(ValueError):
            rr.compare([], quotes, fills, D(0), rr.TICKS + 1)

    def test_tied_crossing_prefers_yes(self):
        books = panel((0, YES, 3500), (0, NO, 3500))
        self.assertEqual(rr.interval([], *books, D(0)), (rr.TICKS // 2, rr.TICKS))
        self.assertEqual(rr.compare([], *books, D(0), rr.TICKS // 2 - 1),
                         rr.Difference(0, "YES", "NO"))

    def test_skip_is_binding_and_an_update_can_be_essential(self):
        quotes, fills = panel((0, YES, 8500), (60, YES, 8500))
        # The new report makes the second purchase attractive. A constant
        # forecast that buys then would already have bought at t=0.
        news = [run.Report(1, 100_000, 30_000, 9500)]
        self.assertEqual([r.second for r in run.replay(news, quotes, fills, D(0), ("A",))], [60])
        self.assertIsNone(rr.interval(news, quotes, fills, D(0)))

    def test_partial_and_unknown_charge_different_amounts(self):
        books, fills = panel((0, YES, 8100))
        for depth, remaining in ((None, D("959.5")), (((8100, D(5)),), D("995.95"))):
            with self.subTest(depth=depth):
                fills[0, YES] = depth
                seen = {}
                select = run.select

                def record(t, quotes, values, last, cash, *args, **kwargs):
                    if set(values) == {"A"}:
                        seen[t] = cash
                    return select(t, quotes, values, last, cash, *args, **kwargs)

                with patch.object(run, "select", record):
                    self.assertIsNone(rr.compare([], books, fills, D(0), 845_000_000_000))
                self.assertEqual(seen[60], remaining)

    def test_historical_bounds_and_neighboring_witnesses(self):
        inputs = run.reports(), *run.books()
        cases = [
            (D(".01"), 841_476_000_001, 879_099_999_999, 900, 1080),
            (D(".04"), 836_156_000_001, 845_904_000_000, -300, 900),
        ]
        for fee, lo, hi, left, right in cases:
            with self.subTest(fee=fee):
                self.assertEqual(rr.interval(*inputs, fee), (lo, hi))
                for fixed in (lo, (lo + hi) // 2, hi):
                    self.assertIsNone(rr.compare(*inputs, fee, fixed))
                self.assertEqual(rr.compare(*inputs, fee, lo - 1).second, left)
                self.assertEqual(rr.compare(*inputs, fee, hi + 1).second, right)
