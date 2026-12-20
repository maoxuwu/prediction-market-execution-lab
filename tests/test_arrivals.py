"""Small paths with known receipt times, plus the frozen 20-hour audit."""

import unittest
from decimal import Decimal as D

from research import arrivals as a
from research import rebuild_arrivals as r
from research.waiting_book import Book
from research.waiting_snapshots import Snapshot, checked


def sheets(t, receipt, ask=4000, size=5_000_000):
    return [Snapshot(t, receipt, yes, ({3000: size}, {ask: size})) for yes in (True, False)]


def pair(event, hour="A", side=0, market=1):
    return [dict(clock=hour, reader="observed", event=str(event), market=str(market),
                 side=str(side), second="300", lag=str(lag), ask="4000",
                 now="4000", wait="0", paid="1") for lag in (1, 5)]


HOURS = {"A": dict(utc="2026-05-06T01", date="2026-05-05", events="1 2"),
         "B": dict(utc="2026-05-06T02", date="2026-05-05", events="1 2")}


class ArrivalTest(unittest.TestCase):
    def test_late_snapshot_and_exact_cut_are_not_known(self):
        rows = sheets(299000, 300000)
        self.assertIsNone(r.orders(Book(rows, checked), 300, 0, 1))
        self.assertEqual(r.orders(Book(r.early(rows), checked), 300, 0, 1),
                         (4000, 4000, 4000))
        grid = dict(zip(r.AUDIT[1:], r.fixed_times({11: rows})))
        self.assertEqual((grid["early_only"], grid["observed_only"]), (2, 0))

    def test_tighter_limit_cannot_chase_and_a_rebound_is_not_a_fill(self):
        rows = sheets(299100, 299900) + sheets(301100, 301300, 3500)
        rows += sheets(305200, 305300, 3600)
        self.assertEqual(r.orders(Book(rows, checked), 300, 0, 1), (4000, 4000, 0))
        rows += sheets(305500, 305600, 3400, size=4_999_999)
        self.assertEqual(r.orders(Book(rows, checked), 300, 0, 1), (4000, 4000, 0))

    def test_missing_size_at_arrival_can_hurt_only_one_path(self):
        rows = sheets(299100, 299900) + sheets(300500, 301000, 4000, size=1)
        rows += sheets(303000, 303000, 3700)
        self.assertEqual(r.orders(Book(rows, checked), 300, 0, 1), (4000, 4000, 3700))
        self.assertEqual(r.orders(Book(r.early(rows), checked), 300, 0, 1), (4000, 0, 3700))
        grid = dict(zip(r.AUDIT[1:], r.fixed_times({11: rows})))
        self.assertEqual(grid["changed"], grid["sheets_alone"])
        self.assertGreater(grid["changed"], 0)

    def test_recheck_cannot_send_a_skipped_order_or_change_its_limit(self):
        rows = sheets(299100, 299900) + sheets(303000, 308000, 3500)
        rows += sheets(305500, 309000, 3700)
        buyer = Book(rows, checked)
        reviewer = Book(r.early(rows), checked)
        self.assertEqual(r.orders(buyer, 300, 0, 1, reviewer), (4000, 4000, 3700))
        self.assertEqual(r.orders(reviewer, 300, 0, 1), (4000, 4000, 0))
        rows = sheets(299100, 299900) + sheets(302000, 302010, 5000)
        rows += sheets(303000, 308000, 3500)
        self.assertEqual(r.orders(Book(rows, checked), 300, 0, 1, Book(r.early(rows), checked)),
                         (4000, 4000, 0))
        with self.assertRaises(ValueError):
            a.panels(HOURS, pair(1) + [dict(x, reader="recheck", ask="4200") for x in pair(1)],
                     audit=True)

    def test_first_consumes_event_even_if_other_contract_can_be_bought_later(self):
        earlier = [dict(x, now="0") for x in pair(1)]
        later = pair(1, "B", market=2)
        for rows in [earlier + later, later + earlier]:
            trials = a.panels(HOURS, rows)["observed", 1]
            first = a.once(trials)
            self.assertEqual([r.market for r in first], [1])
            self.assertEqual(a.score(first, {"2026-05-05"})["neither"], 1)

    def test_duplicate_lag_payment_orientation_or_unpaired_lag_is_an_error(self):
        for rows in (pair(1) * 2, pair(1)[:1], pair(1) + pair(1, "B", side=1),
                     [pair(1)[0], dict(pair(1)[1], second="320")]):
            with self.assertRaises(ValueError):
                a.panels(HOURS, rows)

    def test_cash_and_directional_payment(self):
        u = a.panels(HOURS, pair(1))["observed", 1][0]
        v = u._replace(event=2, now=0, wait=4000, paid=0)
        w = u._replace(event=3, wait=3000)
        x = a.score([u, v, w], {u.day, "empty"})
        self.assertEqual(x["now_only_delta"], D("-2.952"))
        self.assertEqual(x["wait_only_delta"], D("-2.048"))
        self.assertEqual(x["both_delta"], D(".506"))
        self.assertEqual(x["per_day"], (D(".506") - 5) / 3 / 2)
        self.assertEqual(x["delta"], sum(x[g + "_delta"] for g in
                         ("both", "now_only", "wait_only", "neither")))

    def test_full_calendar_includes_silent_dates(self):
        samples, days, grid = a.load()
        self.assertEqual((len(grid), len(days)), (20, 10))
        self.assertEqual(sum(g["changed"] for g in grid.values()), 116)
        rows = samples["observed", 1]
        first = a.once(rows)
        self.assertEqual((len(rows), len(first)), (38, 30))
        x = a.score(first, days)
        self.assertEqual([x[k] for k in ("both", "now_only", "wait_only", "neither")],
                         [17, 8, 1, 4])
        self.assertEqual(x["both_delta"], D(".0356898"))
        self.assertEqual(x["delta"], D("-5.9419386"))
        self.assertEqual(a.score(rows, days)["delta"], D(".1233584"))
        self.assertEqual(sum(r.paid for r in first if r.now and not r.wait), 6)
        reviewed = a.score(a.once(samples["recheck", 1]), days)
        self.assertEqual(reviewed["delta"], D("-5.4514536"))


if __name__ == "__main__":
    unittest.main()
