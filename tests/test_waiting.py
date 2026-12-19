"""Counterexamples for the election timing comparison. No archive or network needed."""

import csv
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

from research import waiting as w
from research import rebuild_waiting as rebuild
from research.waiting_book import Book, MIN_SIZE, Offer, Update, bucket, experiment


def pair(t, ask, size=MIN_SIZE, receipt=None, bid=3000):
    seen = t if receipt is None else receipt
    return [
        Update(t, seen, True, True, bid, ask, False, ask, size),
        Update(t, seen, False, True, 10000 - ask, 10000 - bid, True, 10000 - ask, size),
    ]


def offer(ask, stamp=1):
    return Offer(1000, ask, MIN_SIZE, stamp, None)


def grid(**prices):
    return {s: offer(prices["s" + str(s)]) if "s" + str(s) in prices else None for s in range(61)}


class Evidence(unittest.TestCase):
    def test_neither_clock_may_touch_the_cut(self):
        rows = pair(100, 5000) + pair(200, 4000, receipt=400) + pair(500, 3500, receipt=420)
        book = Book(reversed(rows))
        self.assertIsNone(book.at(100)[0])
        self.assertEqual([book.at(t)[0].ask for t in (400, 401, 500, 501)],
                         [5000, 4000, 4000, 3500])
        self.assertEqual(book.at(300)[0].ask, 5000)  # a later read cannot change an earlier query

    def test_partial_pair_blocks_stale_top_and_duplicates_do_not_add(self):
        a, b = pair(150, 4000, MIN_SIZE - 1)
        rows = pair(100, 5000) + [a, a, b._replace(receipt=170)]
        book = Book(rows)
        self.assertEqual(book.at(170), (None, None))
        self.assertFalse(book.at(171)[0].enough())
        wrong = Book([a, b._replace(size=MIN_SIZE)])
        self.assertIsNone(wrong.at(200)[0].size)
        self.assertIsNone(Book([a, b._replace(bid=5999)]).at(200)[0])

    def test_changed_level_reset_and_zero_prevent_quantity_reuse(self):
        first = pair(100, 5000)
        buried = [row._replace(price=6000 if row.yes else 4000) for row in pair(300, 5000)]
        self.assertTrue(Book(first + buried).at(301)[0].enough())
        for middle in (pair(200, 4000), pair(200, 5000, 0), [first[0]._replace(time=200, change=False)]):
            quote = Book(first + middle + buried).at(301)[0]
            self.assertEqual(quote.ask, 5000)
            self.assertFalse(quote.enough())

    def test_price_updates_do_not_renew_old_size(self):
        book = Book(pair(100, 5000) + [
            Update(200, 201, True, True, 3100, 5000, True, 3100, MIN_SIZE),
            Update(200, 201, False, True, 5000, 6900, False, 6900, MIN_SIZE),
        ])
        yes, no = book.at(30100)
        self.assertTrue(yes.enough(both=True))
        self.assertEqual((yes.stamp, no.ask, no.stamp), (100, 6900, 200))
        self.assertFalse(book.at(30101)[0].enough())
        self.assertTrue(book.at(30101)[1].enough())

    def test_buckets_use_only_current_and_prior_prices(self):
        old = offer(5000)
        for ask, bid, prev, key in [(5200, 5000, old, "jump"), (5200, 5001, old, "narrow"),
                                    (5199, 4800, old, "other"), (5200, 4800, None, "unknown")]:
            self.assertEqual(bucket(offer(ask)._replace(bid=bid), prev), key)


class Timing(unittest.TestCase):
    def test_size_is_required_at_start_trigger_and_arrival(self):
        path = grid(s0=5000, s1=4800, s2=4700, s3=4600)
        self.assertIsNone(experiment(path, 0, "depth20"))
        path[0] = path[0]._replace(size=20_000_000)
        self.assertEqual(experiment(path, 0, "depth20")["wait"].attempts, 0)
        path[2] = path[2]._replace(size=20_000_000)
        self.assertEqual(experiment(path, 0, "depth20")["wait"][:5], (1, 1, 0, 0, 0))
        path[3] = path[3]._replace(size=20_000_000)
        wait = experiment(path, 0, "depth20")["wait"]
        self.assertEqual(wait[:5], (1, 1, 0, 0, 1))
        self.assertEqual(wait.extra.price, D(".20"))  # five-share equivalent
        self.assertIsNone(experiment(path, 0, "depth100"))
        with self.assertRaises(ValueError):
            experiment(path, 0, "typo")

    def test_dollar_is_a_submission_condition(self):
        path = grid(s0=2200, s1=1999, s2=2000, s3=1990)
        self.assertEqual(experiment(path, 0)["wait"].later, 0)
        wait = experiment(path, 0, "dollar")["wait"]
        self.assertEqual((wait.both, wait.cheaper), (1, 1))
        path[0] = offer(1999)
        self.assertIsNone(experiment(path, 0, "dollar"))

    def test_arrival_above_trigger_cannot_use_original_limit_or_retry(self):
        path = grid(s0=5000, s1=4700, s2=4800, s3=4400, s4=4200, s55=4500, s56=4400)
        result = experiment(path, 0)
        self.assertEqual(result["deadline"], result["wait"])
        self.assertEqual(result["wait"][:5], (1, 1, 0, 1, 0))
        # Immediate gets the improved offer and is the only purchase.
        self.assertEqual(result["wait"].difference(D("2.5"), D(0)), D("-.275"))

    def test_deadline_is_a_new_attempt_only_if_the_target_never_appeared(self):
        path = grid(s0=5000, s1=5000, s55=4900, s56=4800)
        result = experiment(path, 0)
        self.assertEqual((result["wait"].attempts, result["deadline"].both), (0, 1))
        path[54] = offer(4800)
        self.assertEqual(experiment(path, 0)["deadline"].later, 0)
        path[54] = None
        path[55] = offer(4800)
        self.assertEqual(experiment(path, 0)["wait"].both, 1)

    def test_lag_can_help_the_buyer_who_does_not_wait(self):
        path = grid(s0=7520, s1=200, s2=190)
        gap = lambda check: experiment(path, 0, check)["wait"].difference(D("2.5"), D(".04"))
        self.assertEqual(gap("instant"), D("3.6933792"))
        self.assertEqual(gap("base"), D(".0051922"))
        self.assertEqual(gap("limit"), gap("instant"))
        self.assertEqual(experiment(path, 0, "dollar")["wait"].attempts, 0)

    def test_new_size_requires_a_strictly_later_stamp_for_each_decision(self):
        path = grid(s0=5000, s1=4700, s2=4600)
        path[1] = offer(4700, 5000)
        path[2] = offer(4600, 6001)
        self.assertEqual(experiment(path, 5000, "new")["wait"][:5], (1, 1, 0, 0, 1))
        self.assertIsNone(experiment(path, 5000, "both"))
        path[0] = path[0]._replace(size=MIN_SIZE - 1)
        self.assertIsNone(experiment(path, 5000))

    def test_every_intention_counts_even_if_neither_can_buy(self):
        records = [(5000, 4900, 4800), (5000, 4500, None), (5000, None, 4700), (5000, None, None)]
        tally = w.total(w.compare(a, i, True, b) for a, i, b in records)
        self.assertEqual((tally.starts, tally.neither, tally.cross(D(0))), (4, 1, None))
        self.assertEqual(tally.difference(D("2.5"), D(0)), D("-.05"))
        for cap, i, b in [(5000, 0, None), (5000, 5001, None), (499, None, 499)]:
            with self.assertRaises(ValueError):
                w.compare(cap, i, True, b)

    def test_cash_identity_on_all_small_outcomes(self):
        for offer_px in (500, 5000, 9000):
            for i in (None, 100, offer_px):
                for b in (None, 100, offer_px):
                    for fee in (D(0), D(".04"), D(".05")):
                        def cost(t):
                            p = D(t) / 10000
                            return p + fee * p * (1 - p)
                        def net(t):
                            return 0 if t is None else 5 * (cost(offer_px) + D(".025") - cost(t))
                        self.assertEqual(w.compare(offer_px, i, True, b).difference(D("2.5"), fee),
                                         net(b) - net(i))


class Audit(unittest.TestCase):
    def test_hours_and_creation_have_explicit_offsets(self):
        self.assertEqual(rebuild.utc("2026-06-03T03:01:02.0123Z").microsecond, 12300)
        self.assertEqual(rebuild.utc("2026-06-03T03Z"), rebuild.utc("2026-06-02T20:00:00-07:00"))
        with self.assertRaises(ValueError):
            rebuild.utc("2026-06-03T03:00")
        hour = dict(utc="2026-06-03T03", date="2026-06-02", sample="challenge", events="a", contracts=1)
        data = dict(market_id="5", condition_id="test", clob_token_ids=["Y", "N"])
        contracts = rebuild.roster({"a": [dict(data, created_at="2026-06-03T02:59:59Z"),
                                          dict(data, created_at="2026-06-03T03:00:00Z")]}, hour)
        self.assertEqual(len(contracts), 1)
        with self.assertRaises(ValueError):
            rebuild.scale(D(".12501"), 10000)

    def test_higher_edge_can_reverse_the_preference(self):
        cards = w.load()
        pooled = w.total(t for k, t in cards.items() if k[0] == "challenge"
                         and k[3:] == ("base", "jump", "wait"))
        self.assertEqual(pooled.cross(D(".04")), D("2.0140488"))
        for edge, positive in [(D(2), True), (D("2.5"), False)]:
            self.assertEqual(pooled.difference(edge, D(".04")) > 0, positive)

    def test_first_is_per_direction_and_empty_hours_stay_empty(self):
        row = dict(sample="primary", date="2026-01-01", clock="Z")
        self.assertEqual(rebuild.survey({}, row), {})
        rows = pair(299900, 5000) + pair(599901, 5000)
        cells = rebuild.survey({1: rows}, row)
        base = ("primary", row["date"], "Z")
        self.assertEqual(cells[base + ("base", "unknown", "wait")].starts, 2)
        self.assertEqual(cells[base + ("first", "unknown", "wait")].starts, 1)

    def test_file_has_both_plans_and_paired_denominators(self):
        with w.DATA.open(encoding="utf-8") as f:
            all_rows = list(csv.reader(f))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.csv"
            for block in (all_rows[:2], all_rows[:3] + [all_rows[1]], [all_rows[0]]):
                with path.open("w", newline="") as f:
                    csv.writer(f).writerows(block)
                with self.assertRaises(ValueError):
                    w.load(path)
        data = w.load()
        with rebuild.INDEX.open(encoding="utf-8") as f:
            hours = list(csv.DictReader(f))
        self.assertEqual((len(hours), sum(int(r["contracts"]) for r in hours)), (18, 986))
        self.assertTrue({k[:3] for k in data} <= {(h["sample"], h["date"], h["clock"]) for h in hours})
        for label, n, count, outcome in [("primary", 144, 16, "1.681096"),
                                          ("challenge", 150, 11, "-.1214878")]:
            def get(check, group=None):
                return w.total(t for k, t in data.items() if k[0] == label and k[3] == check
                               and (not group or k[4] == group) and k[5] == "wait")
            self.assertEqual(get("base").starts, n)
            jump = get("base", "jump")
            self.assertEqual(jump.starts, count)
            self.assertEqual(jump.difference(D("2.5"), D(".04")), D(outcome))
            for variant in ("slow", "instant", "limit", "new"):
                t = get(variant, "jump")
                self.assertEqual((t.starts, t.attempts), (jump.starts, jump.attempts))
            self.assertEqual(get("limit", "jump")[:5], jump[:5])
