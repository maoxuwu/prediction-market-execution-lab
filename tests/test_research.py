"""Hand-computed fractional sweeps, exclusions and the released testnet panel."""

from decimal import Decimal as D
from pathlib import Path
import tempfile
import unittest

from research.archive import Market, SECOND, Snapshot, ladder, load, snapshot
from research.clock import audit, panel, path, pick, results
from research.logging import diagnostics, intervals
from research.rebuild import DECIDE, START, extract, update
from research.study import summary
from research.sweep import Plan, compare, effect, plan, support, take


def asks(*levels):
    return tuple((D(p), D(q)) for p, q in levels)


class Validation(unittest.TestCase):
    def test_merge_equal_levels_and_check_alignment(self):
        self.assertEqual(ladder([.1, .1], [.2, .8], .1, bid=False), asks(("0.1", "1")))
        for px, qty, top in [([.2], [], .2), ([.3, .2], [1, 1], .3), ([.2], [0], .2),
                             ([.2], [-1], .2), ([.2], [float("inf")], .2), ([.2], [1], .3),
                             ([1.2], [1], 1.2), ([-.1], [1], -.1), ([None], [1], None)]:
            with self.subTest(px=px, qty=qty, top=top), self.assertRaises(ValueError):
                ladder(px, qty, top, bid=False)

    def test_crossed_and_empty_are_distinct(self):
        self.assertEqual(snapshot(1, [], [], [], [], None, None, False).status, "ok")
        args = (1, [.6], [1], [.6], [4], .6, .6)
        self.assertEqual(snapshot(*args, True).status, "crossed")
        self.assertEqual(snapshot(*args, False).status, "flag_mismatch")
        self.assertEqual(snapshot(1, [.1, .2], [1, 1], [], [], .1, None, False).status, "malformed")

    def test_age_boundary_and_future_guard(self):
        m = Market("5m", "coin", 130 * SECOND)
        self.assertEqual(m.at("Up", 120, 2).status, "missing_token")
        for t, expected in ((8 * SECOND, "ok"), (8 * SECOND - 1, "stale")):
            m.books["Up", 120] = Snapshot(t, "ok")
            self.assertEqual(m.at("Up", 120, 2).status, expected)
        m.books["Up", 120] = Snapshot(10 * SECOND + 1, "ok")
        with self.assertRaises(ValueError):
            m.at("Up", 120, 2)

    def test_wrong_file_rejected_even_without_parquet_reader(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "updown_5m.parquet").write_bytes(b"wrong version")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                load(Path(d), [120])


class Sweeps(unittest.TestCase):
    def setUp(self):
        self.book = Snapshot(0, "ok", asks((".48", "21.9"), (".50", "18.6"), (".51", "999")))

    def test_floor_after_summing_and_reserve_at_limit(self):
        self.assertEqual(plan(self.book.asks, D(".02")), Plan(D(".50"), 20, 40))
        self.assertEqual(plan(asks((".99", 300)), D(".02")), Plan(D(1), 10, 50))
        self.assertEqual(plan((), D(".02")), Plan(D(0), 0, 0))

    def test_partially_used_last_price_and_tighter_cost_bounds(self):
        book = Snapshot(3, "ok", asks((".47", "20.5"), (".49", "6.25"), (".51", "30")))
        pair = compare(self.book, book)
        x = effect(pair)
        self.assertEqual((x.requested, x.additional, x.debit), (20, D("6.75"), D("3.2975")))
        self.assertEqual((x.lower, x.upper), (D("3.1725"), D("3.375")))
        bounds = list(intervals(pair.small, pair.large, D(".50")))
        self.assertEqual(bounds[1], (D("3.1725"), D("3.36")))
        self.assertEqual(bounds[2], (x.debit, x.debit))
        self.assertEqual(take(pair.large, 20, D(".50")), pair.small)

    def test_small_compatible_but_large_requires_replenishment(self):
        pair = compare(self.book, Snapshot(3, "ok", asks((".48", 40))))
        x = effect(pair)
        self.assertEqual(x.small_ok, (True, True))
        self.assertEqual(x.large_ok, (False, False))
        self.assertEqual(support(self.book.asks, asks((".50", 2)), D(".50")), (False, True))
        self.assertEqual(support(self.book.asks, (), D(".50")), (True, True))

    def test_known_expansion_missing_arrival_and_missing_decision(self):
        valid = compare(self.book, self.book)
        lost = compare(self.book, Snapshot(3, "stale"))
        empty = compare(self.book, Snapshot(3, "ok"))
        unusable = compare(Snapshot(None, "no_prior"), self.book)
        stats = summary([valid, lost, empty, unusable])
        self.assertEqual((stats["known_expansions"], stats["evaluable"], stats["none"]), (3, 2, 1))
        self.assertEqual(stats["missing_arrival_bounds"], [D(".333333333"), D(".666666667")])
        self.assertIsNone(summary([lost])["mean_retention"])
        self.assertEqual(diagnostics([empty])["no_increment"], {"empty": 1})
        with self.assertRaises(ValueError):
            effect(lost)

    def test_weights_disagree(self):
        # A first expansion keeps 20/20 shares. A larger one keeps 0/80.
        large = Snapshot(0, "ok", asks((".48", 100)))
        stats = summary([compare(self.book, self.book), compare(large, Snapshot(3, "ok"))])
        self.assertEqual(stats["mean_retention"], D(".5"))
        self.assertEqual(stats["volume_retention"], D(".2"))


class Clock(unittest.TestCase):
    def test_timestamp_endpoints(self):
        tape = {t: Snapshot(t * 1000, "ok") for t in (-1, 0, 999, 1000)}
        self.assertEqual(pick(tape, 0).stamp, 0)
        self.assertEqual(pick(tape, 0, "floor").stamp, 999000)
        self.assertEqual(pick(tape, 0, "closed").stamp, -1000)
        self.assertEqual(pick({}, 0).status, "no_prior")
        with self.assertRaises(ValueError):
            path(tape, 700)

    def test_snapshot_resets_both_books_and_zero_removes(self):
        state = {}
        update(state, "snapshot", [("a", "bid", .1, 7), ("b", "ask", .9, 7)])
        update(state, "delta", [("a", "bid", .1, 0)])
        self.assertEqual(state, {("b", "ask", 360): 7})
        update(state, "snapshot", [(None, None, None, None)])
        self.assertFalse(state)
        for px in (.333, float("nan"), 1):
            with self.assertRaises(ValueError):
                update(state, "delta", [("a", "ask", px, 1)])

    def test_atomic_publication_and_repeated_snapshot_sequence(self):
        t = START + DECIDE
        first = [("a", "ask", .2, 4), ("b", "bid", .8, 4)]
        rows = [(t-1, 1, "snapshot", *v) for v in first]
        rows += [(t-1, 2, "delta", *v) for v in [("a", "ask", .2, 8), ("b", "bid", .8, 8)]]
        rows += [(t, 2, "snapshot", *v) for v in [("a", "ask", .2, 8), ("b", "bid", .8, 8)]]
        actual, n = extract(rows, 0)
        self.assertEqual(n, 1)
        self.assertEqual(actual, [(0, ms, "", "80:8", 320, "") for ms in (-1, 0)])
        with self.assertRaisesRegex(ValueError, "refresh"):
            extract(rows[:-1], 0)

    def test_decision_example_and_published_counts(self):
        a = panel("a")
        safe, unsafe = path(a[3]), path(a[3], mode="floor")
        self.assertEqual((safe.decision.stamp, unsafe.decision.stamp), (-358000, 954000))
        self.assertEqual(safe.request, Plan(D(".2150"), 46, 232))
        self.assertEqual(unsafe.request, Plan(D(".1925"), 51, 259))
        self.assertEqual(audit(a, "closed")["decision"]["future"], 0)
        for side, sizes, fixed in (("a", 37, 32), ("b", 35, 36)):
            r = results(side)["floor"]
            self.assertEqual((r["rounds"], r["decision"]["future"], r["arrival"]["future"]), (96, 64, 59))
            self.assertEqual((r["size_changed"], r["valid_decisions_both"]), (sizes, 85))
            self.assertEqual((r["vector_changed"], r["vector_changed_fixed_plan"],
                              r["valid_pairs_both"]), (47, fixed, 68))

    def test_replication_is_a_separate_day(self):
        for side, changed, common, exact in (("a", 43, 51, 43), ("b", 44, 48, 35)):
            data = results(side, "2026-12-08")
            r = data["floor"]
            self.assertEqual((r["decision"]["future"], r["arrival"]["future"]), (71, 57))
            self.assertEqual((r["size_changed"], r["valid_decisions_both"]), (changed, 77))
            self.assertEqual(data["closed"]["size_changed"], 0)
            self.assertEqual({v["evaluable"] for v in data["same_rounds"].values()}, {common})
            levels = data["logging"]["cost_by_extra_tiers"]
            self.assertEqual(levels[2]["exact"], exact)
            self.assertLess(levels[2]["width"], levels[0]["width"] / 4)


if __name__ == "__main__":
    unittest.main()
