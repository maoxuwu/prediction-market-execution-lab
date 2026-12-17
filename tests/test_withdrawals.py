import csv
import itertools
import tempfile
import unittest
from pathlib import Path

from research.cent_bids import UNIT
from research.cent_bids import load as cent_panel
from research.rebuild_withdrawals import flows, reviews, write
from research.withdrawals import (
    CAP,
    DOLLAR,
    NEVER,
    VALIDATION,
    Bid,
    PathData,
    Step,
    load,
    report,
    saving,
    timing_control,
    volume_breakdown,
)

BID = Bid("2026-06-09", "example", 1, 1, 0, 52, 1)


class DecisionClock(unittest.TestCase):
    def test_last_available_second_not_lowest_price_in_window(self):
        # At 0 the print at -30 is unknown. At 300 the latest known price is exactly 20c.
        tape = [(-930, 100, 19), (-30, 100, 1), (269, 100, 20), (270, 100, 7)]
        self.assertEqual(list(reviews(tape, 601, 1)), [(5, 19), (605, 7)])
        self.assertEqual(list(reviews(tape, 600, 1)), [(5, 19)])
        self.assertEqual(list(reviews([(-931, 100, 10)], 600, 1)), [])

    def test_complement_before_floor_and_equality(self):
        tape = [(-31, 1000, 800), (31, 1000, 801)]
        self.assertEqual(list(reviews(tape, 301, 0)), [(5, 20), (305, 19)])
        row = PathData(BID, (Step(5, 20), Step(305, 19)))
        self.assertEqual(row.alarms(), (305, NEVER))
        self.assertEqual(row.alarms(19), (NEVER, NEVER))

    def test_cancellation_tie_and_complementary_match(self):
        # A sale hits a real 2c buy at second 4. At second 5 an incoming
        # complementary buy reaches the equivalent 1c level via a resting sale.
        logs = [
            (1, "x", 1, 1, 1, True, False, UNIT, 20_000, 4),
            (1, "x", 1, 2, 1, False, True, UNIT, 20_000, 4),
            (1, "y", 2, 1, 0, False, False, UNIT, 990_000, 5),
            (1, "y", 2, 2, 0, True, True, UNIT, 990_000, 5),
        ]
        by_time = flows(logs)[1, 1]
        self.assertEqual(by_time[5], [0, UNIT, 0, 1, UNIT])
        self.assertEqual(by_time[305], [1_010_204, 1_010_204, 0, 0, 0])
        steps = (Step(5, 19, 100, *by_time[5]), Step(305, 100, 100, *by_time[305]))
        row = PathData(BID, steps)
        self.assertEqual(row.filled(row.alarms()[0]), 0)
        self.assertEqual(row.filled(row.alarms()[0], "inclusive"), UNIT)

    def test_early_peer_alarm_with_no_economic_effect(self):
        steps = (Step(5, 100, 19, CAP, CAP), Step(305, 10, 100, CAP, CAP))
        r = report([PathData(BID, steps)])
        self.assertEqual(r["peer_first"], 1)
        self.assertEqual(r["extra_changed"], 0)
        self.assertEqual(r["standing_min"], -DOLLAR)
        self.assertEqual(r["extra_queue_max"], 0)


class SharedQueue(unittest.TestCase):
    def test_bounds_against_every_integer_allocation_near_cap(self):
        # Leave at most three microshares free, enumerate every allocation of
        # equal-price volume before and between the two cancellations.
        for room, before, through, at in itertools.product(range(4), repeat=4):
            used = CAP - room
            path = PathData(
                BID,
                (
                    Step(5, strict=used, inclusive=used + before),
                    Step(305, strict=through, inclusive=through + at),
                ),
            )
            possible = [
                min(max(0, room - a), through + b) for a in range(before + 1) for b in range(at + 1)
            ]
            self.assertEqual(path.avoided(5, 305), (min(possible), max(possible)))
            self.assertEqual(path.avoided(5, 5), (0, 0))

    def test_payout_flips_quantity_bounds_and_missing_stays_unknown(self):
        self.assertEqual(saving(BID, UNIT, CAP), (2 * UNIT, DOLLAR))
        self.assertEqual(saving(BID._replace(pays=1), UNIT, CAP), (-49 * DOLLAR, -98 * UNIT))
        self.assertEqual(saving(BID._replace(pays=-1), UNIT, CAP), (-49 * DOLLAR, DOLLAR))

    def test_unknown_must_cancel_out_of_a_shared_purchase(self):
        path = PathData(BID._replace(pays=-1), (Step(5, 1, 100, CAP, CAP),))
        r = report([path])
        self.assertEqual((r["own_min"], r["own_max"]), (-DOLLAR, 49 * DOLLAR))
        self.assertEqual((r["own_change_min"], r["own_change_max"]), (0, 0))

    def test_all_front_and_all_back_are_not_portfolio_bounds(self):
        steps = (Step(5, 1), Step(305, inclusive=CAP))
        pair = [PathData(BID, steps), PathData(BID._replace(pays=1), steps)]
        self.assertEqual(report(pair)["own_change_min"], 0)
        self.assertEqual(report(pair, route="inclusive")["own_change_min"], -48 * DOLLAR)
        r = report(pair)
        self.assertEqual((r["own_queue_min"], r["own_queue_max"]), (-49 * DOLLAR, DOLLAR))


class VolumeWeights(unittest.TestCase):
    def test_cap_is_shared_across_matches_and_intervals(self):
        first = Step(5, inclusive=40 * UNIT, buys=2, bought=40 * UNIT)
        later = Step(305, inclusive=40 * UNIT, buys=1, bought=40 * UNIT)
        winner = PathData(BID._replace(pays=1), (first, later))
        loser = PathData(BID._replace(yes=0), (first,))
        r = volume_breakdown([winner, loser, PathData(BID._replace(contract=2), ())])
        self.assertEqual(r["observed"]["shares"], 120 * UNIT)
        self.assertEqual(r["capped"]["shares"], 90 * UNIT)
        self.assertEqual(r["capped"]["paid"], 50 * UNIT)
        self.assertEqual(r["capped"]["active"], 2)
        self.assertEqual(r["standing"]["shares"], 0)

    def test_unresolved_volume_stays_in_the_denominator(self):
        step = Step(5, inclusive=UNIT, buys=1, bought=UNIT)
        p = PathData(BID._replace(pays=-1), (step,))
        r = volume_breakdown([p])["observed"]
        self.assertEqual((r["shares"], r["paid"], r["unknown"]), (UNIT, 0, UNIT))
        self.assertEqual((r["gross_min"], r["gross_max"]), (-2 * UNIT, 98 * UNIT))


class CompressedPaths(unittest.TestCase):
    def test_reject_malformed_or_duplicated_steps(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work)
            for i, steps in enumerate(
                [
                    [Step(5), Step(5)],
                    [Step(5, 19), Step(305, 22)],
                    [Step(30)],
                    [Step(5, strict=3, inclusive=2)],
                    [Step(5, inclusive=5, buys=1, bought=50)],
                    [Step(5, direct=1)],
                    [Step(172805, 5)],
                ]
            ):
                folder = p / str(i)
                write([(BID, steps)], folder)
                with self.subTest(steps=steps), self.assertRaises(ValueError):
                    load(folder)

    def test_untouched_order_survives_round_trip(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "panel"
            write([(BID, ())], folder)
            self.assertEqual(load(folder), [PathData(BID, ())])
            with (folder / "bids.csv").open("a", newline="") as stream:
                csv.writer(stream).writerow((2, *BID))
            with self.assertRaises(ValueError):
                load(folder)


class PublishedReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = load()
        cls.june = [p for p in cls.paths if p.bid.day in VALIDATION]

    def test_original_dates_reconcile_before_capping(self):
        original = {(r.day, r.event, r.contract, r.yes): r for r in cent_panel() if r.eligible == 1}
        dates = {k[0] for k in original}
        seen = set()
        for path in self.paths:
            if path.bid.day in dates:
                key = path.bid[:4]
                r = original[key]
                seen.add(key)
                self.assertEqual(path.bid.pays, r.pays)
                self.assertEqual(sum(s.strict for s in path.steps), r.back2)
                self.assertEqual(sum(s.inclusive for s in path.steps), r.front2)
        self.assertEqual(seen, set(original))

    def test_four_dates_and_single_race_exclusion(self):
        self.assertEqual((len(self.paths), len(self.june)), (434, 80))
        r = report(self.june)
        self.assertEqual((r["standing_hits"], r["standing_wins"]), (19, 3))
        self.assertEqual((r["own_hits"], r["own_wins"]), (3, 1))
        self.assertEqual((r["own_saved_losers"], r["own_lost_winners"]), (700 * UNIT, 56_051_020))
        self.assertEqual(r["own_change_min"], 14 * DOLLAR - 98 * 56_051_020)
        self.assertEqual((r["peer_first"], r["extra_changed"]), (14, 0))
        self.assertEqual(timing_control(self.june), (53, 0, 0))
        self.assertEqual(r["day_min"], 49 * DOLLAR)
        outside = [
            p for p in self.june if p.bid.event != "colorado-governor-republican-primary-winner"
        ]
        self.assertEqual(report(outside)["own_change_min"], 14 * DOLLAR)
        self.assertEqual(report(self.june, route="direct")["own_change_min"], 922 * UNIT)
        self.assertEqual(
            sum(
                report([p for p in self.june if p.bid.day == d])["own_change_min"] > 0
                for d in VALIDATION
            ),
            3,
        )

    def test_both_paying_directions_are_linked_and_depend_on_matching_route(self):
        race = "colorado-governor-republican-primary-winner"
        a, b = [p for p in self.june if p.bid.event == race]
        self.assertEqual((a.bid.pays, a.bid.yes, b.bid.pays, b.bid.yes), (1, 1, 1, 0))
        self.assertEqual(a.alarms(), (92_705, 92_405))
        self.assertEqual(b.alarms(), (92_405, 92_705))
        self.assertEqual(a.filled(NEVER), 6_051_020)
        self.assertEqual(b.filled(NEVER), CAP)
        self.assertEqual(sum(p.filled(NEVER, "direct") for p in (a, b)), 0)
        with self.assertRaises(ValueError):
            a.filled(92_704)

    def test_direction_and_share_counts_have_different_break_even_signs(self):
        r = volume_breakdown(self.june)
        observed = r["observed"]
        self.assertEqual((observed["paying"], observed["active"]), (1, 15))
        self.assertEqual((observed["paid"], observed["shares"]), (10_204_050, 2_831_524_350))
        self.assertGreater(50 * observed["paying"], observed["active"])
        self.assertLess(50 * observed["paid"], observed["shares"])
        self.assertEqual((r["capped"]["paid"], r["capped"]["shares"]), (10_204_050, 572_226_950))
        self.assertEqual(r["capped"]["gross_min"], -124_048_900)
        for route in ("strict", "inclusive", "direct"):
            alt = volume_breakdown(self.june, route)
            self.assertEqual(alt["observed"], observed)
            self.assertEqual(alt["capped"], r["capped"])
            self.assertEqual(
                alt["standing"]["gross_min"], report(self.june, route=route)["standing_min"]
            )

    def test_reweighting_the_development_buys_changes_the_sign(self):
        r = volume_breakdown([p for p in self.paths if p.bid.day not in VALIDATION])
        for name in ("observed", "capped"):
            self.assertEqual((r[name]["paying"], r[name]["active"]), (3, 50))
        self.assertLess(r["observed"]["gross_max"], 0)
        self.assertGreater(r["capped"]["gross_min"], 0)

    def test_real_matches_remain_separate_from_replay(self):
        r = report(self.june)
        self.assertEqual(r["before_legs"] + r["after_legs"], 64)
        self.assertEqual(r["before_qty"] + r["after_qty"], 2_831_524_350)
        self.assertEqual(r["before_min"] + r["after_min"], 100 * 10_204_050 - 2 * 2_831_524_350)
        self.assertLess(r["own_queue_max"], 0)
        self.assertGreater(r["own_optional_max"], 0)
