import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from research import cutoff
from research.waiting_book import Book
from research.waiting_snapshots import Snapshot, checked


def sheet(time, received=None):
    return [Snapshot(time, time if received is None else received, side,
                     ({4500: 5_000_000}, {5500: 5_000_000})) for side in (True, False)]


def replay(events):
    counts = {case: Counter() for case in cutoff.CASES}
    cutoff.collect(Book(events, checked), counts)
    return counts


class SizeAge(unittest.TestCase):
    def test_one_unchanged_book_three_different_boundaries(self):
        # Each side's first visible second is 301. Nothing happens afterwards.
        cells = replay(sheet(300000))
        for (age, lifetime, lag), c in cells.items():
            at_limit = age + 5 + lag == lifetime
            self.assertEqual(c["pairs"], 2)
            self.assertEqual(c["higher"], 2 if at_limit else 0)
            self.assertEqual(c["lower"], 0)
            self.assertEqual(c["change"], 200 * cutoff.BP if at_limit else 0)

    def test_receipt_at_delivery_excluded_then_visible(self):
        # The second wait arrives at 331. An update then is too late.
        def late(receipt):
            book = Book(sheet(300000) + sheet(330500, receipt), checked)
            return cutoff.advantage(book, 325, 0, 1)

        self.assertEqual(late(331000), -100 * cutoff.BP)
        self.assertEqual(late(330999), 0)

    def test_same_price_with_a_new_size_time_breaks_the_pair(self):
        cells = replay(sheet(300000) + sheet(324500))
        # The new sheet later crosses 24s itself, once per side.
        self.assertEqual(cells[24, 30, 1]["pairs"], 2)
        self.assertEqual(cells[20, 30, 1]["pairs"], 4)

    def test_matched_counts_and_moving_gap(self):
        x = cutoff.totals()
        for a, b in zip(cutoff.CASES[::2], cutoff.CASES[1::2]):
            self.assertEqual(x[a]["pairs"], x[b]["pairs"])
        for age, n, lag, other in ((20, 836, 5, 1), (24, 750, 1, 5)):
            self.assertEqual(x[age, 30, lag]["pairs"], n)
            self.assertGreater(x[age, 30, lag]["change"], 0)
            self.assertLess(x[age, 30, other]["change"], 0)

    def test_rejects_missing_duplicate_and_mismatched_cells(self):
        rows = cutoff.DATA.read_text(encoding="utf-8").splitlines(keepends=True)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "case.csv"
            for variant in (rows[:-1], rows + rows[1:2],
                            rows[:-1] + [rows[-1].replace(",0,0,0,0", ",1,0,0,0")]):
                path.write_text("".join(variant), encoding="utf-8")
                with self.assertRaises(ValueError):
                    cutoff.totals(path)
