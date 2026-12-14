import io
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from decimal import Decimal, Inexact, localcontext

from marketlab.depth import Level
from marketlab.replay import CAPS, CASH_BUFFER, WALLET, WINDOWS, Window, main, replay


D = Decimal


class ReplayTests(unittest.TestCase):
    def test_truncating_the_tape_or_changing_future_books_cannot_rewrite_the_past(self):
        for caps in CAPS:
            path = replay(*caps)
            for n in range(1, len(WINDOWS) + 1):
                with self.subTest(caps=caps, length=n):
                    prefix = WINDOWS[:n]
                    future = tuple(replace(w, decision_asks=(), arrival_asks=())
                                   for w in WINDOWS[n:])
                    self.assertEqual(replay(*caps, prefix), path[:n])
                    self.assertEqual(replay(*caps, prefix + future)[:n], path[:n])
                    # The current arrival can affect this fill and later
                    # budgets, but the current request has already been made.
                    last = replace(prefix[-1], arrival_asks=(Level(D(".01"), 40),))
                    altered = replay(*caps, (*prefix[:-1], last))
                    self.assertEqual(altered[-1].requested, path[n-1].requested)

    def test_reported_debits_and_net_survive_hostile_decimal_contexts(self):
        for precision in (2, 28, 96):
            for trap in (True, False):
                with self.subTest(precision=precision, trap=trap), localcontext() as ctx:
                    ctx.prec = precision
                    ctx.traps[Inexact] = trap
                    ctx.clear_flags()
                    with redirect_stdout(io.StringIO()) as output:
                        main()
                    rows = [s.split() for s in output.getvalue().splitlines()[2:6]]
                    self.assertEqual([row[-2:] for row in rows], [
                        ["10.74", "3.26"], ["11.61", "3.39"],
                        ["10.42", "3.58"], ["25.95", "7.05"],
                    ])
                    self.assertEqual(ctx.prec, precision)
                    self.assertFalse(ctx.flags[Inexact])

    def test_allowance_larger_than_all_spendable_cash_is_nonbinding(self):
        huge = 10**100
        for a, b in ((huge, 6), (11, huge), (huge, huge)):
            self.assertEqual(replay(a, b), replay(min(a, 27), min(b, 27)))

    def test_fee_in_reservation_even_when_displayed_price_is_much_lower(self):
        cheap = (Level(D(".50"), 20),)
        first = Window("Bell", 1, 2, 3, cheap, cheap)
        step, = replay(8, 8, (first,))
        self.assertEqual(step.requested, 8)  # 9 * .88 fits, 9 * .90 does not.
        self.assertEqual(step.simulated_fill.debit, D("4.16"))

    def test_greedy_purchases_can_displace_more_valuable_later_fills(self):
        for cap, sizes, net in ((17, [0, 18, 4, 1], "5.07"), (18, [0, 20, 2, 0], "4.86")):
            with self.subTest(cap=cap):
                steps = replay(18, cap)
                self.assertEqual([s.simulated_fill.quantity for s in steps], sizes)
                self.assertEqual(sum(sizes) - sum(s.simulated_fill.debit for s in steps),
                                 D(net))

    def test_fixed_arrival_order_across_the_four_policies(self):
        cases = (
            (11, 6, [0, 6, 6, 2], "10.74", "3.26"),
            (28, 6, [0, 6, 6, 3], "11.61", "3.39"),
            (11, 14, [0, 12, 2, 0], "10.42", "3.58"),
            (28, 14, [0, 15, 15, 3], "25.95", "7.05"),
        )
        for total, trial, expected, expected_debit, expected_net in cases:
            with self.subTest(total=total, trial=trial):
                steps = replay(total, trial)
                self.assertEqual([s.trial for s in steps], [w.trial for w in WINDOWS])
                sizes = [s.simulated_fill.quantity for s in steps]
                debit = sum(s.simulated_fill.debit for s in steps)
                self.assertEqual(sizes, expected)
                self.assertEqual(debit, D(expected_debit))
                self.assertEqual(sum(sizes) - debit, D(expected_net))

    def test_withdrawal_and_better_book_cannot_change_submitted_size(self):
        heron = WINDOWS[0]
        immediate = replay(28, 14, (heron,), immediate=True)[0]
        late = replay(28, 14, (heron,))[0]
        self.assertEqual((immediate.requested, late.requested), (11, 11))
        self.assertEqual((immediate.simulated_fill.quantity, late.simulated_fill.quantity), (11, 0))
        scarce = replace(heron, decision_asks=(Level(D(".74"), 2),),
                         arrival_asks=(Level(D(".67"), 30),))
        improved = replay(28, 14, (scarce,))[0]
        self.assertEqual((improved.requested, improved.simulated_fill.quantity), (2, 2))
        self.assertEqual(improved.simulated_fill.debit, D("1.38"))
        expensive = replace(scarce, arrival_asks=(Level(D(".89"), 5),))
        self.assertEqual(replay(28, 14, (expensive,))[0].simulated_fill.quantity, 0)

    def test_report_must_be_received_by_the_decision(self):
        trial = WINDOWS[1]
        late = replace(trial, pass_received=trial.decision_at + 1)
        self.assertEqual(replay(28, 14, (late,))[0].requested, 0)
        on_time = replace(trial, pass_received=trial.decision_at)
        self.assertEqual(replay(28, 14, (on_time,))[0].requested, 15)

    def test_each_cap_includes_fees_and_survives_repeated_trial(self):
        offers = (Level(D(".88"), 100),)
        first = Window("Bell", 0, 1, 4, offers, offers)
        followup = replace(first, decision_at=6, arrives_at=9)
        other = replace(first, trial="Drum", decision_at=12, arrives_at=15)
        steps = replay(80, 16, (first, followup, other))
        self.assertEqual([s.simulated_fill.quantity for s in steps], [17, 0, 13])
        debit = sum(s.simulated_fill.debit for s in steps)
        self.assertEqual(debit, WALLET - CASH_BUFFER)
        for total, per_trial in [(0, 16), (80, 0)]:
            self.assertEqual(replay(total, per_trial, (first,))[0].requested, 0)

    def test_terminated_order_releases_unused_reserve_on_same_trial(self):
        first = WINDOWS[0]
        fresh = replace(first, decision_at=12, arrives_at=15,
                        arrival_asks=(Level(D(".78"), 2),))
        steps = replay(28, 14, (first, fresh))
        self.assertEqual([s.requested for s in steps], [11, 11])
        self.assertEqual([s.simulated_fill.quantity for s in steps], [0, 2])

    def test_rejects_duplicate_reordered_or_overlapping_windows(self):
        first, second = WINDOWS[:2]
        for tape in [(first, first), (second, first),
                     (first, replace(second, decision_at=first.arrives_at))]:
            with self.subTest(tape=tape), self.assertRaises(ValueError):
                replay(28, 14, tape)
        for total, trial in [(True, 6), (11, -1)]:
            with self.assertRaises(ValueError):
                replay(total, trial)

    def test_missing_identity_cannot_group_unrelated_trial_budgets(self):
        for name in (None, "", "   "):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "identity"):
                replay(28, 14, (replace(WINDOWS[0], trial=name),))

    def test_summary_math_is_independent_of_callers_decimal_precision(self):
        with localcontext() as ctx:
            ctx.prec = 2
            steps = replay(28, 14)
            self.assertEqual(steps[1].simulated_fill.debit, D("11.34"))
            self.assertEqual(steps[2].simulated_fill.quantity, 15)


if __name__ == "__main__":
    unittest.main()
