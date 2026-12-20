import unittest
from collections import Counter
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory

from research import offsets
from research.waiting_book import Book
from research.waiting_snapshots import Snapshot, checked


def depth(t, bid=4500, ask=5500, size=5_000_000, receipt=None):
    return [Snapshot(t, t if receipt is None else receipt, yes, ({bid: size}, {ask: size}))
            for yes in (True, False)]


class TimingOffsets(unittest.TestCase):
    def test_no_sale_without_five_at_both_checks(self):
        for top in (depth(329700, bid=4400), depth(329700, size=4_999_999)):
            book = Book(depth(328900) + top, checked)
            self.assertIsNone(offsets.exit_bid(book, 300, 0))
        late = Book(depth(328900, receipt=329000), checked)
        self.assertIsNone(offsets.exit_bid(late, 300, 0))

    def test_sell_limit_and_improvement_for_both_tokens(self):
        book = Book(depth(328500) + depth(329500, bid=4700, ask=5100), checked)
        self.assertEqual(offsets.exit_bid(book, 300, 0), 4700)
        self.assertEqual(offsets.exit_bid(book, 300, 1), 4900)

    def test_same_time_and_late_updates_cannot_refresh_a_purchase(self):
        book = Book(depth(300000) + depth(300200, receipt=301000), checked)
        self.assertEqual(offsets.renewed(book, 0, 300, 5500), 0)
        later = Book(depth(305001), checked)
        self.assertEqual(offsets.renewed(later, 0, 305, 5500), 5500)

    def test_age_boundary_and_round_trip_fee(self):
        # At t=300, a 55c offer is ten seconds old. Wait gets 50c.
        # At t=330 a sale at 51c still loses money after two fees.
        rows = depth(290000) + depth(304000, ask=5000) + depth(328500, bid=5100)
        cells = [Counter() for _ in range(300)]
        offsets.collect(Book(rows, checked), cells)
        self.assertEqual((cells[0]["recent"], cells[1]["recent"]), (2, 0))
        self.assertEqual(cells[0]["cheaper"], 1)
        self.assertEqual(cells[0]["exits"], 1)
        self.assertEqual(cells[0]["positive"], 0)
        self.assertEqual(cells[0]["fresh_saving"], 0)

    def test_two_untouched_intents_still_count(self):
        cell = Counter(starts=3, recent=1, recent_now_only=1)
        self.assertEqual(3 * offsets.difference(cell, 100, "recent_"), -5)

    def test_missing_or_duplicated_offset_is_not_an_empty_day(self):
        rows = offsets.DATA.read_text().splitlines(keepends=True)
        with TemporaryDirectory() as root:
            path = Path(root) / "example.csv"
            for lines, reason in ((rows[:-1], "missing"), (rows + [rows[-1]], "repeated")):
                path.write_text("".join(lines))
                with self.assertRaisesRegex(ValueError, reason):
                    offsets.report(path=path)

    def test_published_results(self):
        values, counts = offsets.report()
        self.assertEqual([counts[k] for k in ("starts", "cheaper", "exits", "positive")],
                         [37159, 2970, 1077, 0])
        for rule, wins, average, middle in [("", 107, .044, -.181),
                                            ("recent_", 200, .307, .092),
                                            ("fresh_", 122, -.005, -.044)]:
            v = values[rule]
            self.assertEqual(len(v), 300)
            self.assertEqual(sum(x > 0 for x in v), wins)
            self.assertAlmostEqual(float(mean(v)), average, places=3)
            self.assertAlmostEqual(float(median(v)), middle, places=3)
