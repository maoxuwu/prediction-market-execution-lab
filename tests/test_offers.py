"""Behavioral checks for the one-cent order-book exhibit."""

import shutil
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from research.offers import DATA, SPAN, Quote, Record, Window, load
from research.rebuild_offers import states


def mirror(ms, bid, ask, size, side="SELL"):
    price = ask if side == "SELL" else bid
    reverse = "BUY" if side == "SELL" else "SELL"
    return [
        (ms, 1, "price_change", side, price, size, bid, ask),
        (ms, 0, "price_change", reverse, 1000 - price, size, 1000 - ask, 1000 - bid),
    ]


class Updates(unittest.TestCase):
    def test_same_liquidity_is_not_added_twice(self):
        data = mirror(7, 2, 10, 4900)
        self.assertEqual(list(states(data, 1)), [Quote(7, 2, 10, 7, 4900)])
        self.assertEqual(list(states(data, 0)), [Quote(7, 990, 998, -1, 0)])

    def test_conflict_at_one_timestamp_has_no_file_order(self):
        data = mirror(4, 2, 10, 5010) + mirror(4, 2, 11, 7000)
        for stream in (data, list(reversed(data)), data[:1]):
            self.assertEqual(list(states(stream, 1)), [Quote(4, -1, -1, -1, 0)])

    def test_tied_sizes_use_lower_and_zero_clears_evidence(self):
        a = mirror(3, 1, 10, 5100) + mirror(3, 1, 10, 4999)
        self.assertEqual(list(states(a, 1)), [Quote(3, 1, 10, 3, 4999)])
        a += mirror(3, 1, 10, 0)
        self.assertEqual(list(states(a, 1)), [Quote(3, 1, 10, -1, 0)])

    def test_bid_movement_does_not_refresh_the_offer_size(self):
        data = (
            mirror(10, 1, 9, 5000)
            + mirror(13, 3, 9, 7200, "BUY")
            + mirror(15, 3, 8, 7500, "BUY")
        )
        self.assertEqual(
            list(states(data, 1))[1:],
            [Quote(13, 3, 9, 10, 5000), Quote(15, 3, 8, -1, 0)],
        )

    def test_reset_and_size_disagreement_invalidate_prior_quantity(self):
        data = mirror(7, 1, 10, 5000)
        for break_ in (
            [(8, 0, "book", None, None, None, None, None)],
            mirror(8, 1, 10, 4900)[:1] + mirror(8, 1, 10, 8000)[1:],
        ):
            path = list(states(data + break_ + mirror(9, 1, 10, 50, "BUY"), 1))
            self.assertEqual(path[-1], Quote(9, 1, 10, -1, 0))


class Inspection(unittest.TestCase):
    def test_separate_clocks_and_price_limits(self):
        record = Record(
            Window(2000, 5, 5, 100, 1, 200),
            (
                Quote(85, 1, 150, 85, 6000),
                Quote(200, 1, 5, 200, 5000),
                Quote(301, 1, 5, 301, 4999),
            ),
        )
        self.assertEqual(record.inspect("sale", 99)[0], "higher")
        self.assertEqual(record.inspect("sale", 100)[0], "shown")
        self.assertEqual(record.inspect("sale", 100, same_price=True)[0], "higher")
        self.assertEqual(record.inspect("offer", 100)[0], "shown")
        self.assertEqual(record.inspect("offer", 101)[0], "short")
        self.assertEqual(record.inspect("offer", 1800), ("censored", None))

    def test_ask_age_can_bind_when_prices_are_fresh(self):
        rec = Record(
            Window(2000, 2, 10, -1, -1, 0),
            (Quote(0, 1, 10, 0, 5000), Quote(999, 3, 10, 0, 5000)),
        )
        self.assertEqual(rec.inspect("offer", 1000)[0], "shown")
        self.assertEqual(rec.inspect("offer", 1000, age=999)[0], "unknown")
        self.assertEqual(rec.inspect("offer", 1001)[0], "unknown")

    def test_absent_prices_and_one_sided_book(self):
        rec = Record(
            Window(1000, 3, 10, 50, 10, 100),
            (
                Quote(100, 0, 10, 100, 5000),
                Quote(110, -1, -1, -1, 0),
                Quote(120, 4, 1000, -1, 0),
            ),
        )
        self.assertEqual(rec.inspect("sale", 0), ("unknown", None))
        self.assertEqual(rec.inspect("offer", 0)[0], "unknown")
        self.assertEqual(rec.inspect("offer", 15)[0], "unknown")
        self.assertEqual(rec.inspect("offer", 20)[0], "empty")

    def test_outside_saved_interval_and_missing_trigger_fail(self):
        rec = Record(Window(50000, 1, 10, -1, -1, 0), (Quote(0, 1, 10, 0, 5000),))
        self.assertEqual(rec.inspect("offer", SPAN)[0], "unknown")
        for args in [
            ("sale", 0),
            ("other", 0),
            ("offer", SPAN + 1),
            ("offer", True),
            ("offer", -1),
            ("offer", 0, False),
            ("offer", 0, 0),
            ("offer", 0, 50, -1),
            ("offer", 0, 50, 1, 1),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                rec.inspect(*args)


class Panel(unittest.TestCase):
    def test_invalid_pack_cannot_silently_change_denominators(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (
                "offer_sources.json",
                "bids.csv",
                "offer_windows.csv",
                "offer_paths.csv",
            ):
                shutil.copyfile(DATA / name, root / name)
            for name, pattern in (
                ("offer_paths.csv", "Unordered quotes"),
                ("offer_windows.csv", "Incomplete roster"),
            ):
                file = root / name
                lines = file.read_text().splitlines(keepends=True)
                edit = lines[:2] + lines[1:] if "paths" in name else lines[:-1]
                file.write_text("".join(edit))
                with self.assertRaisesRegex(ValueError, pattern):
                    load(root)
                shutil.copyfile(DATA / name, file)

    def test_census_and_rechecks(self):
        records = load()
        sales = [r for r in records.values() if r.window.sale >= 0]
        asks = [r for r in records.values() if r.window.offer >= 0]
        self.assertEqual(
            (
                len(records),
                len(sales),
                len(asks),
                sum(r.window.sale >= 0 for r in asks),
            ),
            (65, 13, 13, 11),
        )
        self.assertEqual(
            Counter(r.inspect("sale", 1000)[0] for r in sales),
            {"higher": 10, "unknown": 2, "shown": 1},
        )
        self.assertEqual(
            sum(r.inspect("sale", 1000, same_price=True)[0] == "shown" for r in sales),
            0,
        )
        self.assertEqual(
            Counter(r.inspect("offer", 1000)[0] for r in asks),
            {"shown": 7, "short": 2, "unknown": 3, "higher": 1},
        )
        self.assertEqual(
            sum(r.inspect("offer", 1000, age=999)[0] == "shown" for r in asks), 3
        )

    def test_two_durations_in_one_race(self):
        records = load()
        for identifier, last_size, below, higher in [
            (433, 8970, 11848, 16317),
            (434, 7, 44, 44),
        ]:
            r = records[identifier]
            t = r.window.offer
            first = next(q for q in r.quotes if q.ms >= t and q.ask > 10)
            drop = next(
                q for q in r.quotes if q.ms >= t and (q.ask > 10 or q.size < 5000)
            )
            last = max(q.size_ms for q in r.quotes if t <= q.ms < drop.ms)
            self.assertEqual(
                (last - t, drop.ms - t, first.ms - t), (last_size, below, higher)
            )


if __name__ == "__main__":
    unittest.main()
