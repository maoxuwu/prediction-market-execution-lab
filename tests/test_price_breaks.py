"""Point-in-time and payout counterexamples. No external inputs."""

import csv
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D

from research import price_breaks as p
from research import rebuild_price_breaks as r
from research import waiting_snapshots as s
from research.waiting_book import Book, MIN_SIZE, Update


def pair(t, bid, ask, buying=False, received=None, size=MIN_SIZE):
    rx = t if received is None else received
    price = bid if buying else ask
    return [
        Update(t, rx, True, True, bid, ask, buying, price, size),
        Update(t, rx, False, True, 10000 - ask, 10000 - bid, not buying, 10000 - price, size),
    ]


def event(ask=4000):
    return pair(269000, 4500, 5500) + pair(299100, 3000, ask)


class FirstBreak(unittest.TestCase):
    def test_no_volume_or_late_prior_price(self):
        book = pair(269000, 4500, 5500, received=270000) + pair(299100, 3000, 4000)
        # Before second 300 the midpoint at second 270 is unknown.
        self.assertEqual(r.first({1: book}, {1: "A"})["A"][0], 301)
        broken = pair(269000, 4500, 5500) + pair(299100, 3000, 4000, size=MIN_SIZE - 1)
        self.assertEqual(r.first({1: broken}, {1: "A"}), {})

    def test_fee_prevents_a_nominal_two_cent_discount(self):
        self.assertEqual(r.first({1: event(4800)}, {1: "A"}), {})
        self.assertEqual(r.net(4000), D("0.4096"))

    def test_select_before_receipt_no_replacement(self):
        gone = event(4000) + pair(300200, 3000, 4400)
        # A worse edge on a different market has size at arrival. Keep the better signal.
        messages = {5: event(4200), 4: gone, 7: event(4000)}
        rows = list(r.observations(messages, r.first(messages, {k: "A" for k in messages})))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][:5], ("A", 4, 0, 300, 1))
        self.assertEqual(rows[0][8], 0)
        self.assertEqual(rows[0][10], 0)

    def test_no_side_and_new_size_clock(self):
        rows = pair(269000, 4500, 5500) + pair(299000, 6100, 6800, True)
        self.assertEqual(r.first({8: rows}, {8: "B"})["B"][3], 1)
        self.assertEqual(r.purchase(Book(rows), 300000, 1, 3900, 1), (5 * r.net(3900), 0))
        rows += pair(300002, 6200, 6800, True)
        self.assertEqual(r.purchase(Book(rows), 300000, 1, 3900, 1), (5 * r.net(3800), 1))

    def test_wait_uses_the_new_limit_and_sale_rechecks_bid(self):
        rows = event() + pair(304000, 3000, 3500) + pair(305500, 3000, 3600)
        rows += pair(359000, 5000, 5500, True) + pair(361000, 4900, 5500, True)
        a, b, *_ = r.observations({1: rows}, r.first({1: rows}, {1: "C"}))
        self.assertEqual(a[7:12], (1, 5 * r.net(4000), 0, 0, 0))
        self.assertEqual(a[12], D("2.45"))
        self.assertEqual(b[12], 0)

    def test_unknown_payout_is_shared_and_a_sale_closes_the_position(self):
        row = dict(now=D("1"), wait=D("0.9"), endpoint="", sale=D("2"))
        self.assertEqual(p.difference(row), (D("0.1"), D("0.1")))
        row["wait"] = 0
        self.assertEqual(p.difference(row), (-4, 1))
        self.assertEqual(p.difference(row, sell=True), (-1, -1))

    def test_equal_date_weights_include_the_zero_days(self):
        row = dict(day="a", now=1, wait=0, endpoint="0")
        self.assertEqual(p.summarize([row, row], {"a", "b"}), (2, 2, D("0.5"), D("0.5")))

    def test_panel_and_one_event_reversal(self):
        rows, days = p.load()
        self.assertEqual(len(days), 16)
        a = [r for r in rows if r["lag"] == "1" and r["panel"] == "reset"]
        b = [r for r in rows if r["lag"] == "5" and r["panel"] == "reset"]
        self.assertEqual(len(a), 16)
        self.assertEqual(p.summarize(a, days)[:2], (D("-14.847033"), D("-9.847033")))
        self.assertEqual(p.summarize(b, days)[0], D("2.9328078"))
        self.assertEqual(p.summarize([r for r in b if r["event"] != "527423"], days)[0],
                         D("-0.9036722"))


def sheets(t=500, received=510):
    row = {"timestamp": t, "timestamp_received": received}
    yes = dict(row, bids='[["0.2","3"],["0.3","7"]]', asks='[["0.4","5"]]')
    no = dict(row, bids='[["0.6","5"]]', asks='[["0.7","7"],["0.8","3"]]')
    return [s.snapshot(yes, 0, True), s.snapshot(no, 0, False)]


class SnapshotChecks(unittest.TestCase):
    def test_require_both_receipts_then_accept_the_matching_levels(self):
        y, n = sheets()
        events = pair(200, 3000, 4000) + [y, n._replace(receipt=700)]
        book = Book(events, s.checked)
        self.assertEqual(book.at(510)[0].stamp, 200)
        self.assertEqual(book.at(700), (None, None))
        yes, no = book.at(701)
        self.assertEqual((yes.ask, yes.size, yes.stamp), (4000, MIN_SIZE, 500))
        self.assertEqual((no.ask, no.size, no.opposite), (7000, 7000000, MIN_SIZE))
        self.assertEqual(Book(events, s.reset).at(701), (None, None))

    def test_same_price_is_no_excuse_to_reuse_an_older_size(self):
        events = pair(100, 3000, 4000, size=10000000) + sheets()
        self.assertEqual(Book(events, s.checked).at(511)[0].size, MIN_SIZE)
        reset = pair(600, 3000, 4000)[0]._replace(change=False)
        events += [reset] + pair(700, 3000, 4000, buying=True)
        self.assertIsNone(Book(events, s.checked).at(800)[0].size)

    def test_matching_changes_and_snapshot_are_one_observation(self):
        events = sheets() + pair(500, 3000, 4000)
        for order in [events, events[::-1], events + events]:
            self.assertEqual(Book(order, s.checked).at(520)[0].size, MIN_SIZE)
        for bad in [pair(500, 3000, 4200), pair(500, 3000, 4000, size=0),
                    [events[2]._replace(change=False)], [events[2]._replace(size=1)]]:
            self.assertIsNone(s.checked(events + bad))

    def test_hidden_disagreement_away_from_the_top(self):
        events = sheets() + pair(500, 3000, 4000)
        a, b = pair(500, 3000, 4000, True, size=3000000)
        x, y = a._replace(price=2000), b._replace(price=8000)
        self.assertIsNone(s.checked(events + [x]))
        self.assertIsNotNone(s.checked(events + [x, y]))
        self.assertIsNone(s.checked(events + [x._replace(size=1), y._replace(size=1)]))
        events[0].depth[0][2000] = 1
        self.assertIsNone(s.checked(events))

    def test_malformed_or_crossed_book_is_a_reset(self):
        row = dict(timestamp=1, timestamp_received=2, asks='[["0.4","1"]]')
        for bids in ['[]', None, '[["0.2","1"],["0.20","2"]]', '[["0.4","3"]]', '["12"]',
                     '[["NaN","7"]]', '[["0.20001","5"]]', '[["0.2","0"]]']:
            self.assertIsNone(s.snapshot(dict(row, bids=bids), 0, True).depth)

    def test_reselect_only_with_evidence_visible_at_the_decision(self):
        events = {4: event(4200), 7: pair(269000, 4500, 5500) + sheets(299900, 300000)}
        labels = {4: "A", 7: "A"}
        self.assertEqual(r.first(events, labels, s.checked)["A"][2], 4)
        events[7] = events[7][:2] + sheets(299900, 299999)
        self.assertEqual(r.first(events, labels)["A"][2], 4)
        self.assertEqual(r.first(events, labels, s.checked)["A"][2], 7)

    def test_missing_cells_impossible_updates_and_fixed_reselection_are_rejected(self):
        rows, _ = p.load()
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)
            name = "waiting_hours.csv"
            (dest / name).write_bytes((p.DATA / name).read_bytes())
            for key, value in (("lag", "2"), ("attempted", "x"), ("wait_update", "1"),
                               ("market", "1000")):
                with (dest / "price_breaks.csv").open("w", newline="", encoding="utf-8") as f:
                    out = csv.DictWriter(f, p.HEADER, extrasaction="ignore")
                    out.writeheader()
                    for row in rows:
                        if row["panel"] == "fixed" and row["event"] == "403295":
                            if key == "market" or row["lag"] == "1":
                                row = {**row, key: value}
                        out.writerow(row)
                with self.assertRaises(ValueError, msg=key):
                    p.load(dest)

    def test_checking_depth_and_rescanning_change_different_things(self):
        rows, days = p.load()
        self.assertEqual(len(rows), 240)
        starts = {k: {r["event"]: (r["second"], r["market"], r["side"])
                      for r in rows if r["panel"] == k} for k in p.PANELS}
        self.assertEqual(starts["reset"], starts["fixed"])
        self.assertEqual(len(starts["fixed"].items() - starts["rescan"].items()), 5)
        for panel, expected in [("fixed", "-0.5017522"), ("rescan", "-0.8522122")]:
            sub = [r for r in rows if r["panel"] == panel and r["lag"] == "5"]
            self.assertEqual(p.summarize(sub, days)[:2], (D(expected), D(expected)))
        base = [r for r in rows if r["panel"] == "rescan" and r["lag"] == "1"]
        a, b, c, d = p.summarize(base, days)
        self.assertEqual((a, b), (D("-7.650293"), D("-2.650293")))
        self.assertLess(c, 0)
        self.assertGreater(d, 0)
        self.assertEqual(p.summarize(base, days, sell=True)[:2], (D("-4.157513"), D("0.842487")))
