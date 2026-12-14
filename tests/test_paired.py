from contextlib import closing
from dataclasses import replace
from decimal import Decimal as D, Inexact, localcontext
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from marketlab.journal import Balance, History, IntentJournal
from marketlab.paired import A, B, B_OPEN, FIRST, OPEN, TWO, WALLET, rebuild, repair, run


class TwoBuys(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "orders.db"

    def test_different_requests_can_produce_identical_inventory(self):
        cases = [
            ("Top only", 2, 2, "6.00"), ("Above limit", 2, 2, "6.00"),
            ("Partial fill", 8, 2, "6.00"), ("Full fill", 8, 8, "2.40"),
            ("Zero fill", 8, 0, "7.16"), ("Stale quote", 0, 0, "7.16"),
        ]
        for label, asked, filled, cash in cases:
            path = self.path.with_name(label)
            with self.subTest(case=label), localcontext() as ctx:
                ctx.prec = 1
                ctx.traps[Inexact] = True
                request, ledger = run(path, label)
                self.assertEqual((request, ledger.cash, ledger.realized_pnl), (asked, D(cash), 0))
                self.assertEqual((ledger.position("A"), ledger.position("B")), (-8, -filled))
                self.assertEqual(ledger.total_fees, D(f"{8+filled}e-2"))
                with IntentJournal(path) as journal:
                    proofs = journal.resolved_buys(WALLET)
                    self.assertEqual(len(proofs), 2 if asked else 1)
                    if asked:
                        self.assertEqual(proofs[-1][1].orders[0].request.quantity, asked)
                        self.assertEqual(journal.status("second"), "MATCHED_ORDER")
                    else:
                        with self.assertRaisesRegex(ValueError, "unknown"):
                            journal.status("second")

    def test_repair_redeems_only_same_market_pairs_and_consumes_fifo_cost(self):
        _, ledger = run(self.path, "Partial fill")
        self.assertEqual(ledger.remaining_cost, 4)
        repair(ledger)
        self.assertEqual(ledger.cash, D("7.80"))
        self.assertEqual(ledger.realized_pnl, D("-.30"))
        self.assertEqual(ledger.remaining_cost, D("1.90"))
        self.assertEqual(ledger.lots("A")[0].cost, D(".74"))
        self.assertEqual((ledger.position("A"), ledger.position("B")), (-2, -2))
        repair(ledger)
        self.assertEqual(ledger.cash, D("7.80"))

    def test_final_pnl_for_every_settlement_and_a_fresh_rebuild_each_time(self):
        run(self.path, "Top only")
        states = [("YES", "NO"), ("NO", "YES"), ("NO", "NO"), ("YES", "YES")]
        with IntentJournal(self.path) as journal:
            for offset, pnls in [(False, ["-2", "4", "6", "-4"]),
                                 (True, ["-.20", "-.20", "1.80", "-2.20"])]:
                for (a, b), expected in zip(states, pnls):
                    ledger = rebuild(journal, WALLET, 1000)
                    if offset:
                        repair(ledger)
                    ledger.settle("A", a)
                    ledger.settle("B", b)
                    self.assertEqual(ledger.remaining_cost, 0)
                    self.assertEqual(ledger.realized_pnl, D(expected))
                    self.assertEqual(ledger.cash, 10 + D(expected))

    def test_process_exit_after_permission_and_after_recovery_commit(self):
        # Abrupt exits bypass context managers and all in-memory bookkeeping.
        common = ("import os, sys\nfrom pathlib import Path\n"
                  "from marketlab.paired import IntentJournal, A, OPEN, FIRST\n"
                  "j = IntentJournal(Path(sys.argv[1]))\n")
        for stage, body in enumerate([
            "j.prepare('a', A, OPEN)\nj.mark_maybe_sent('a', 11)\n",
            "j.recover('a', FIRST)\n",
        ]):
            proc = subprocess.run([sys.executable, "-B", "-c", common + body + "os._exit(42)",
                                   str(self.path)], cwd=Path(__file__).resolve().parents[1],
                                  timeout=15)
            self.assertEqual(proc.returncode, 42)
            with IntentJournal(self.path) as journal:
                self.assertFalse(journal.mark_maybe_sent("a", 12))
                if stage == 0:
                    with self.assertRaisesRegex(ValueError, "unresolved"):
                        rebuild(journal, WALLET, 1000)
                else:
                    self.assertEqual(rebuild(journal, WALLET, 1000).cash, D("7.16"))
                    self.assertEqual(journal.recover("a", FIRST), "MATCHED_ORDER")
                    self.assertEqual(rebuild(journal, WALLET, 1000).position("A"), -8)

    def test_local_proofs_can_still_disagree_across_orders(self):
        with IntentJournal(self.path) as journal:
            journal.prepare("a", A, OPEN)
            journal.mark_maybe_sent("a", 11)
            journal.recover("a", FIRST)
            journal.prepare("b", B, replace(B_OPEN, cash_cents=717))
            journal.mark_maybe_sent("b", 23)
            with self.assertRaisesRegex(ValueError, "unresolved"):
                rebuild(journal, WALLET, 1000)
            history = replace(TWO, closing=replace(TWO.closing, cash_cents=601))
            self.assertEqual(journal.recover("b", history), "MATCHED_ORDER")
            with self.assertRaisesRegex(ValueError, "opening"):
                rebuild(journal, WALLET, 1000)

    def test_no_effect_does_not_create_a_fill_or_consume_a_preparation(self):
        with IntentJournal(self.path) as journal:
            journal.prepare("a", A, OPEN)
            journal.mark_maybe_sent("a", 11)
            empty = History("end", WALLET, "A", "NO", 10, Balance(21, 1000, 0), True, (), ())
            for start, close in [(11, 21), (10, 20)]:
                bad = replace(empty, starts_at=start, closing=replace(empty.closing, at=close))
                self.assertEqual(journal.recover("a", bad), "POSSIBLY_SENT")
            self.assertEqual(journal.recover("a", empty), "NO_EFFECT")
            journal.prepare("b", B, Balance(22, 1000, 0))
            ledger = rebuild(journal, WALLET, 1000)
            self.assertEqual((ledger.cash, ledger.total_fees, ledger.lots("A")), (10, 0, ()))
            self.assertEqual(journal.status("b"), "PREPARED")
            with self.assertRaisesRegex(ValueError, "no sent"):
                rebuild(journal, "unknown", 1000)
            journal.claim("old", "opaque")
            journal.confirm("old", "external")
            with self.assertRaisesRegex(ValueError, "opaque"):
                rebuild(journal, WALLET, 1000)

    def test_final_aggregate_does_not_establish_fifo_order_when_times_tie(self):
        t1, t2 = FIRST.trades
        with IntentJournal(self.path) as journal:
            journal.prepare("a", A, OPEN)
            journal.mark_maybe_sent("a", 11)
            history = replace(FIRST, trades=(t1, replace(t2, at=t1.at)))
            self.assertEqual(journal.recover("a", history), "MATCHED_ORDER")
            with self.assertRaisesRegex(ValueError, "sequence"):
                rebuild(journal, WALLET, 1000)

    def test_readback_rechecks_proof_before_projecting(self):
        run(self.path, "Full fill")
        # Corrupt only this throwaway fixture.
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE recovery SET order_id = 'wrong' WHERE intent_id = 'second'")
        with IntentJournal(self.path) as journal:
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                rebuild(journal, WALLET, 1000)


if __name__ == "__main__":
    unittest.main()
