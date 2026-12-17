import argparse
import io
import unittest
from contextlib import redirect_stdout
from decimal import Decimal as D

from research.queue_case import BOOK, FLOW, OTHER, paired, queue_fill, report, shares


class QueueTests(unittest.TestCase):
    def test_joining_behind_displayed_shares(self):
        ahead = BOOK[0].size
        trade = FLOW[1]
        self.assertEqual(queue_fill(50, ahead, trade), 0)
        self.assertEqual(queue_fill(50, ahead - D('961.698'), trade), 0)
        self.assertEqual(queue_fill(50, ahead - 1000, trade), D('38.302'))
        self.assertEqual(queue_fill(50, ahead - D('1011.698'), trade), 50)
        self.assertEqual(queue_fill(50, 0, trade), 50)

    def test_partition_of_incoming_volume(self):
        for amount in range(12):
            for ahead in range(12):
                for size in range(8):
                    received = sum(ahead <= i < ahead + size for i in range(amount))
                    self.assertEqual(queue_fill(size, ahead, amount), received)
        with self.assertRaises(ValueError):
            queue_fill(10, -1, 4)

    def test_pair_cash_and_residual(self):
        yes, no = FLOW[1], OTHER[1]
        paid = yes * D('0.5') + no * D('0.499')
        for last in BOOK[1:]:
            locked, remainder = paired(yes, no, BOOK[0], last.bid)
            self.assertEqual(locked, D('0.053'))
            self.assertEqual(locked + remainder, no + (yes-no)*last.bid - paid)
        self.assertEqual(remainder, D('3820.0162'))
        with self.assertRaises(ValueError):
            paired(1, 3, BOOK[0], BOOK[-1].bid)

    def test_invalid_sizes(self):
        for value in ("-1", "1.2345678", "NaN", "Infinity", "1e200", "five"):
            with self.assertRaises(argparse.ArgumentTypeError):
                shares(value)
        for size, gone in [(0, 0), (128, 0), (1, 40000), (5, -1)]:
            with self.assertRaises(ValueError):
                report(size, gone)

    def test_insufficient_depth_at_intermediate_mark(self):
        out = io.StringIO()
        with redirect_stdout(out):
            report(D('100'), D('0'))
        self.assertIn("only 90 shares", out.getvalue())
        self.assertNotIn("-$6.4", out.getvalue())
        self.assertIn("$9.90", out.getvalue())
