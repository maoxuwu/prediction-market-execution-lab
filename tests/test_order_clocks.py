"""Clock arithmetic, repeated matches and alignment with the withdrawal sample."""

import csv
import itertools
import shutil
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from research.order_clocks import DATA, Fill, bounds, panel


def leg(maker, incoming, quantity, lag_m, lag_a):
    return Fill(maker, incoming, quantity, lag_m, lag_a, 0, 20, 50, 1, 0)


class ClockTest(unittest.TestCase):
    def test_order_difference_and_zero_timestamp(self):
        paid = leg(1, 7, 100, 3689, 2263)
        self.assertEqual(paid.lead, 1426)
        self.assertEqual(leg(2, 8, 200, 17, 23).lead, -6)
        missing = leg(3, 9, 300, 2000, -1)
        self.assertIsNone(missing.lead)
        self.assertEqual(bounds([paid, missing], 1426, 0), (100, 400))
        self.assertEqual(bounds([paid, missing], 1427, 0), (0, 300))

    def test_two_clock_limits_with_shared_orders(self):
        # The first two purchases share a maker. The latter two share a taker.
        legs = [leg(1, 4, 500, 80, 19), leg(1, 5, 400, 80, 25), leg(2, 5, 350, 84, 25)]
        for threshold in (55, 57, 60, 63, 65, 66):
            totals = []
            for a, b, x, y in itertools.product(range(-2, 3), repeat=4):
                offsets = {1: a, 2: b, 4: x, 5: y}
                totals.append(sum(f.micros for f in legs
                                  if f.lead + offsets[f.match] - offsets[f.order] >= threshold))
            self.assertEqual(bounds(legs, threshold, 2), (min(totals), max(totals)))

    def test_invalid_clock_error(self):
        for t, eps in [(-1, 0), (0, -1), (1.5, 0), (0, True)]:
            with self.assertRaises(ValueError):
                bounds([], t, eps)
        self.assertEqual(bounds([], 1000, 1), (0, 0))

    def test_position_uses_only_strictly_prior_fresh_reports(self):
        f = leg(1, 2, 100, 100, 50)
        self.assertEqual(f.position(), "join")
        for bid, ask, age, tag in [
            (19, 200, 1000, "improve"), (19, 200, 1001, "unknown"),
            (21, 50, 1, "behind"), (19, 20, 1, "marketable"),
            (19, 50, 0, "unknown"), (-1, -1, -1, "unknown"),
        ]:
            self.assertEqual(f._replace(bid=bid, ask=ask, age_ms=age).position(), tag)

    def test_published_legs_and_separate_counts(self):
        records = panel()
        self.assertEqual(len(records), 64)
        self.assertEqual(len({f.order for _, f in records}), 54)
        self.assertEqual(len({f.match for _, f in records}), 46)
        self.assertEqual(len({i for i, _ in records}), 15)
        self.assertEqual(sum(f.micros for _, f in records), 2_831_524_350)
        self.assertEqual(bounds([f for _, f in records], 60000, 5000), (942_435_200, 1_095_987_800))
        ages = defaultdict(list)
        for _, f in records:
            ages[f.order].append(f.maker_ms)
        self.assertEqual(max(max(x) - min(x) for x in ages.values()), 69000)
        case, = [f for i, f in records if i == 434]
        self.assertEqual((case.micros, case.lead, case.position()), (10_204_050, 1426, "improve"))

    def test_disagreeing_quote_duplicate_and_wrong_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("bids.csv", "bid_paths.csv"):
                shutil.copyfile(DATA / name, root / name)
            name = "order_clocks.csv"
            with (DATA / name).open(newline="") as source:
                header, *rows = csv.reader(source)
            for i, field, new in [
                (0, "ask", 50), (0, "micros", int(rows[0][3]) + 50),
                (2, "match", rows[1][2]), (2, "incoming_ms", -2),
            ]:
                changed = [line.copy() for line in rows]
                changed[i][header.index(field)] = str(new)
                with (root / name).open("w", newline="") as output:
                    csv.writer(output).writerows([header, *changed])
                with self.assertRaises(ValueError):
                    panel(root)
