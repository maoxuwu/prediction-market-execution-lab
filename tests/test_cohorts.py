import unittest
from fractions import Fraction
from random import Random

from marketlab.cohorts import Capital, ExitAllocation, Flow, analyse


class CohortTests(unittest.TestCase):
    def test_equal_unit_turnover_can_release_different_cost(self):
        for cheap, dear in [(1, 99), (99, 1)]:
            flows = [Flow(0, "A", "entry", 1, cheap), Flow(0, "A", "entry", 1, dear),
                     Flow(5, "A", "normal", 1)]
            report = analyse(flows, as_of=10, horizon=10)
            self.assertEqual(report.normal_exit_fraction, Fraction(1, 2))
            c = report.capital
            self.assertEqual(c, Capital(100, dear, 500 + 5 * dear, 10))
            self.assertEqual(c.average_locked_fraction, Fraction(100 + dear, 200))

    def test_missing_cost_is_not_free_and_young_lots_do_not_change_mature_cost(self):
        entry = Flow(0, "A", "entry", 2, 10)
        unknown = Flow(0, "B", "entry", 1)
        self.assertIsNone(analyse([entry, unknown], as_of=10, horizon=10).capital)
        self.assertIsNone(analyse([entry], as_of=1, horizon=10).capital)
        events = [entry, Flow(4, "A", "repair", 1), Flow(9, "B", "entry", 1),
                  Flow(10, "A", "normal", 1)]
        c = analyse(events, as_of=10, horizon=10).capital
        self.assertEqual(c, Capital(20, 0, 140, 10))
        for cost, horizon in [(0, 10), (100, 0)]:
            event = Flow(0, "A", "entry", 2, cost)
            c = analyse([event], as_of=10, horizon=horizon).capital
            self.assertIsNone(c.average_locked_fraction)
        for kind, cost in [("entry", -1), ("entry", True), ("normal", 1), ("repair", 0)]:
            with self.assertRaises(ValueError):
                Flow(0, "A", kind, 1, cost)

    def test_cost_time_matches_one_share_at_a_time_on_a_calendar_clock(self):
        rng = Random(501)
        for _ in range(80):
            events, units, queue = [], [], []
            for t in range(24):
                if not queue or rng.randrange(2):
                    n, cost = rng.randint(1, 4), rng.randrange(101)
                    events.append(Flow(t, "A", "entry", n, cost))
                    for _ in range(n):
                        unit = [t, cost, 100]
                        units.append(unit)
                        queue.append(unit)
                else:
                    n = rng.randint(1, len(queue))
                    events.append(Flow(t, "A", rng.choice(["normal", "repair"]), n))
                    for _ in range(n):
                        queue.pop(0)[2] = t
            horizon = rng.randint(0, 12)
            c = analyse(events, as_of=20, horizon=horizon).capital
            mature = [(t, cost, exit_at) for t, cost, exit_at in units if t + horizon <= 20]
            self.assertEqual(c.initial_cents, sum(cost for _, cost, _ in mature))
            self.assertEqual(c.outstanding_cents, sum(cost for t, cost, end in mature
                                                      if end > t + horizon))
            self.assertEqual(c.cent_seconds, sum(cost for t, cost, end in mature
                                                 for s in range(t, t + horizon) if s < end))

    def test_partial_exit_spans_two_cohorts_with_different_deadlines(self):
        events = [
            Flow(0, "A", "entry", 6), Flow(4, "A", "entry", 4),
            Flow(5, "A", "normal", 4), Flow(6, "A", "repair", 1),
            Flow(11, "A", "normal", 3), Flow(18, "A", "entry", 2),
        ]
        report = analyse(events, as_of=20, horizon=10)
        self.assertEqual(report.cohorts[0].exits, (
            ExitAllocation(5, "normal", 4), ExitAllocation(6, "repair", 1),
            ExitAllocation(11, "normal", 1),
        ))
        self.assertEqual(report.cohorts[1].exits, (ExitAllocation(11, "normal", 2),))
        self.assertEqual(report.mature_quantity, 10)
        self.assertEqual(report.normal_by_horizon, 6)
        self.assertEqual(report.repair_by_horizon, 1)
        self.assertEqual(report.unexited_by_horizon, 3)
        self.assertEqual(report.too_young_quantity, 2)
        self.assertEqual(report.normal_exit_fraction, Fraction(3, 5))

    def test_future_exit_and_future_entry_do_not_affect_current_snapshot(self):
        initial = [Flow(1, "A", "entry", 2)]
        report = analyse(initial, as_of=10, horizon=9)
        extended = initial + [Flow(12, "A", "normal", 2), Flow(13, "A", "entry", 3)]
        self.assertEqual(analyse(extended, as_of=10, horizon=9), report)
        self.assertEqual(report.normal_exit_fraction, 0)
        self.assertEqual(report.unexited_by_horizon, 2)
        self.assertEqual(report.cohorts[0].exits, ())

    def test_young_early_exit_does_not_inflate_mature_fraction(self):
        events = [Flow(0, "A", "entry", 2), Flow(9, "B", "entry", 9),
                  Flow(10, "B", "normal", 9)]
        report = analyse(events, as_of=10, horizon=10)
        self.assertEqual(report.normal_exit_fraction, 0)
        self.assertEqual(report.unexited_by_horizon, 2)
        self.assertEqual(report.too_young_quantity, 9)

    def test_endpoint_is_inclusive_and_gaps_count_as_calendar_time(self):
        events = [Flow(10, "A", "entry", 2), Flow(110, "A", "normal", 1),
                  Flow(111, "A", "normal", 1)]
        report = analyse(events, as_of=200, horizon=100)
        self.assertEqual(report.normal_exit_fraction, Fraction(1, 2))
        self.assertEqual(report.unexited_by_horizon, 1)

    def test_no_mature_quantity_has_undefined_fraction(self):
        events = [Flow(3, "A", "entry", 8)]
        self.assertIsNone(analyse(events, as_of=5, horizon=9).normal_exit_fraction)
        self.assertIsNone(analyse([], as_of=5, horizon=9).normal_exit_fraction)

    def test_same_second_respects_receipt_order(self):
        first, exit_fill = Flow(0, "A", "entry", 2), Flow(0, "A", "repair", 2)
        self.assertEqual(analyse([first, exit_fill], as_of=0, horizon=0).repair_by_horizon, 2)
        with self.assertRaisesRegex(ValueError, "inventory"):
            analyse([exit_fill, first], as_of=0, horizon=0)

    def test_cannot_consume_another_stream_or_more_than_remaining(self):
        for key, quantity in [("B", 1), ("A", 3)]:
            with self.subTest(key=key, quantity=quantity), self.assertRaisesRegex(ValueError, "inventory"):
                analyse([Flow(0, "A", "entry", 2), Flow(1, key, "normal", quantity)],
                        as_of=10, horizon=5)

    def test_bad_data_is_not_silently_sorted_or_scored(self):
        with self.assertRaisesRegex(ValueError, "chronological"):
            analyse([Flow(2, "A", "entry", 1), Flow(1, "A", "entry", 1)], as_of=5, horizon=2)
        for args in [(1, "", "normal", 3), (1, "A", "order", 3),
                     (1, "A", "entry", True), (-1, "A", "entry", 2)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                Flow(*args)
        with self.assertRaises(ValueError):
            analyse([], as_of=1, horizon=-1)


if __name__ == "__main__":
    unittest.main()
