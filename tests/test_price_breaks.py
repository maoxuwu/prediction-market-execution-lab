"""Point-in-time and payout counterexamples. No external inputs."""

import unittest
from decimal import Decimal as D

from research import price_breaks as p
from research import rebuild_price_breaks as r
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
        rows = list(r.observations(messages, {k: "A" for k in messages}))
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
        a, b, *_ = r.observations({1: rows}, {1: "C"})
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
        a = [r for r in rows if r["lag"] == "1"]
        b = [r for r in rows if r["lag"] == "5"]
        self.assertEqual(len(a), 16)
        self.assertEqual(p.summarize(a, days)[:2], (D("-14.847033"), D("-9.847033")))
        self.assertEqual(p.summarize(b, days)[0], D("2.9328078"))
        self.assertEqual(p.summarize([r for r in b if r["event"] != "527423"], days)[0],
                         D("-0.9036722"))
