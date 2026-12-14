import unittest
from dataclasses import replace
from decimal import Decimal as D, Inexact, localcontext

from marketlab.bounds import BASE, RAISED, books, identify, missed_trial, net, tier_example
from marketlab.depth import Level
from marketlab.recording import Arrival, Summary, summarise
from marketlab.replay import WINDOWS, Window, replay


HIDDEN = tuple(replace(w, arrival_asks=None) for w in WINDOWS)


class EvidenceTests(unittest.TestCase):
    def test_exact_finite_sets_include_but_do_not_assume_the_known_tape(self):
        cases = [
            (BASE, RAISED, 588, 8, ".44"),
            ((28, 6), (28, 14), 294, 74, "3.66"),
            (BASE, (28, 6), 588, 2, ".13"),
            (RAISED, (28, 14), 1080, 224, "3.47"),
        ]
        for old, new, n, distinct, maximum in cases:
            with self.subTest(old=old, new=new):
                log = replay(*old)
                result = identify(HIDDEN, log, old, new)
                self.assertEqual((result.worlds, len(result.changes)), (n, distinct))
                self.assertEqual((result.changes[0], result.changes[-1]), (0, D(maximum)))
                known = identify(WINDOWS, log, old, new)
                self.assertEqual(known.worlds, 1)
                self.assertEqual(known.changes, (net(replay(*new)) - net(log),))
                self.assertIn(known.changes[0], result.changes)

    def test_missing_is_distinct_from_an_empty_book_even_without_an_order(self):
        tape = missed_trial()
        with self.assertRaisesRegex(ValueError, "missing arrival"):
            replay(*BASE, tape)
        self.assertEqual(replay(*BASE, tape, immediate=True)[1].requested, 0)
        observed = (tape[0], replace(tape[1], arrival_asks=()), tape[2])
        log = replay(*BASE, observed)
        self.assertEqual([s.requested for s in log], [6, 0, 6])
        self.assertEqual(identify(observed, log, BASE, RAISED).changes, (D(".02"),))
        result = identify(tape, log, BASE, RAISED)
        self.assertEqual(result.worlds, 6)
        self.assertEqual(result.changes, tuple(map(D, ["-.08", "-.06", "-.04", "-.02", "0", ".02"])))

    def test_price_tiers_change_the_sign_despite_identical_total_sizes_and_log(self):
        six, nine = tier_example(6), tier_example(9)
        self.assertEqual(replay(*BASE, six), replay(*BASE, nine))
        self.assertEqual(net(replay(*BASE, six)), D("3.19"))
        for path, amounts, result in [(six, [0, 756, 240, 87], "3.17"),
                                      (nine, [0, 714, 320, 0], "3.66")]:
            self.assertEqual([sum(x.quantity for x in w.arrival_asks) for w in path],
                             [0, 10, 5, 3])
            steps = replay(*RAISED, path)
            self.assertEqual([s.simulated_fill.debit * 100 for s in steps], amounts)
            self.assertEqual(net(steps), D(result))
        # The six-cheap case cannot occur under cheapest-prefix thinning.
        self.assertNotIn(six[1].arrival_asks, books(HIDDEN[1]))
        self.assertIn(six[1].arrival_asks, books(HIDDEN[1], by_tier=True))
        self.assertEqual(len(books(HIDDEN[1], by_tier=True)), 180)
        self.assertEqual(len(books(HIDDEN[3])), 4)  # .91 is above the limit.

    def test_log_filter_keeps_execution_prices_and_checks_later_requests(self):
        log = replay(*BASE, tier_example(6))
        # Six cheap shares are known. With independent tiers there are
        # four choices at .68 and eighteen at .82, all others fixed.
        partial = (tier_example(6)[0], HIDDEN[1], *tier_example(6)[2:])
        result = identify(partial, log, BASE, RAISED, by_tier=True)
        self.assertEqual(result.worlds, 4 * 18)
        self.assertIn(D("-.02"), result.changes)
        self.assertIn(D(".47"), result.changes)
        for bad in (log[:-1], (*log[:-1], replace(log[-1], requested=4)),
                    (replace(log[0], trial="X"), *log[1:])):
            with self.assertRaises(ValueError):
                identify(partial, bad, BASE, RAISED, by_tier=True)
        with self.assertRaisesRegex(ValueError, "compatible"):
            identify(WINDOWS, log, BASE, RAISED)

    def test_retaining_only_first_eleven_arrival_shares_can_hide_a_twelfth(self):
        tapes = []
        for n in (11, 12):
            tapes.append(tuple(replace(w, arrival_asks=books(w)[n] if w.trial == "Otter" else ())
                               for w in HIDDEN))
        short, long = tapes
        self.assertEqual(replay(*BASE, short), replay(*BASE, long))
        self.assertEqual([net(replay(*RAISED, t)) for t in tapes], [D("3.02"), D("3.18")])
        self.assertEqual(net(replay(*BASE, short)), D("1.80"))

    def test_eliminating_a_conflict_does_not_determine_the_exact_change(self):
        # Even with Heron, Otter and Lynx known, an unrequested Marten matters.
        tape = (*WINDOWS[:3], HIDDEN[3])
        values = identify(tape, replay(*RAISED), RAISED, (28, 14))
        self.assertEqual(values.changes, tuple(map(D, ["3.08", "3.21", "3.34", "3.47"])))

    def test_both_policies_see_the_same_one_shot_book_under_low_precision(self):
        offered = list(WINDOWS[1].decision_asks)
        tape = (Window("A", 0, 1, 2, iter(offered), offered),)
        offered.clear()
        with localcontext() as ctx:
            ctx.prec = 1
            ctx.traps[Inexact] = True
            log = replay(*BASE, tape)
            self.assertEqual(net(log), D("1.80"))
            self.assertEqual(identify(tape, log, BASE, RAISED).changes, (D("1.38"),))

    def test_exhaustion_limits_reject_without_returning_truncated_bounds(self):
        huge = replace(HIDDEN[0], decision_asks=(Level(D(".50"), 10**18),))
        with self.assertRaisesRegex(ValueError, "too many books"):
            books(huge)
        tape = tuple(replace(HIDDEN[0], decision_at=20*i+1, arrives_at=20*i+3)
                     for i in range(5))
        with self.assertRaisesRegex(ValueError, "too many compatible paths"):
            identify(tape, replay(0, 0, tape, immediate=True), (0, 0), RAISED)

    def test_refined_cells_count_each_original_log_once_and_ignore_zero_ties(self):
        def row(n, change):
            return Arrival((), (n,), D(change))

        one = [row(1, -1), row(1, 1), row(2, -3), row(2, 1)]
        two = [row(1, 0), row(1, 1), row(2, -1), row(3, -1)]
        self.assertEqual(summarise([one, two], lambda r: None), Summary(2, D(4), 0))
        self.assertEqual(summarise([one, two], lambda r: r.sizes), Summary(1, D(4), 2))


if __name__ == "__main__":
    unittest.main()
