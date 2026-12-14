"""Recompute numeric claims in the public tables. Formatting may change."""

from decimal import Decimal
from pathlib import Path
import unittest

from marketlab.bounds import BASE, RAISED, net, tier_example
from marketlab.demo import run
from marketlab.replay import CAPS, FEE, LIMIT, WALLET, CASH_BUFFER, WINDOWS, replay


ROOT = Path(__file__).resolve().parents[1]


def table(path, first_column):
    lines = iter((ROOT / path).read_text(encoding="utf-8").splitlines())
    for line in lines:
        if line.startswith("|") and line.split("|")[1].strip() == first_column:
            next(lines)  # alignment row
            break
    else:
        raise AssertionError(f"missing table in {path}: {first_column}")
    rows = []
    for line in lines:
        if not line.startswith("|"):
            break
        rows.append([cell.strip().replace("−", "-") for cell in line.strip("|").split("|")])
    return rows


def numbers(row):
    return [Decimal(cell.replace(",", "")) for cell in row]


class PublishedTables(unittest.TestCase):
    def test_headline_replays(self):
        rows = table("README.md", "Otter asks at arrival")
        self.assertEqual(len(rows), 2)
        for row, cheap in zip(rows, (6, 9)):
            tape = tier_example(cheap)
            old, new = replay(*BASE, tape), replay(*RAISED, tape)
            self.assertEqual(row[0], f"{cheap} at 0.68 and {10-cheap} at 0.82")
            self.assertEqual(numbers(row[2].split("/")), [s.simulated_fill.quantity for s in new])
            self.assertEqual(numbers([row[1], *row[3:]]), [net(old), net(new), net(new) - net(old)])

    def test_original_second_leg_outcomes(self):
        rows = table("README.md", "Second-leg depth")
        self.assertEqual([int(row[0]) for row in rows], [0, 2, 5])
        for depth, holding, *pnl in rows:
            outcome = run(int(depth))
            size = outcome["open YES shares"]
            self.assertEqual(holding, f"{size} YES" if size else "Flat")
            self.assertEqual(numbers(pnl), [outcome["realised P&L"], outcome["terminal P&L if YES"],
                                            outcome["terminal P&L if NO"]])

    def test_shared_wallet_and_four_rules(self):
        path = "docs/decision-replay.md"
        rows = table(path, "Trial")  # The first table is the decision tape.
        self.assertEqual([r[0] for r in rows], [w.trial for w in WINDOWS])
        rows = table(path, "Total cap")
        self.assertEqual(len(rows), len(CAPS))
        for row, caps in zip(rows, CAPS):
            self.assertEqual(tuple(numbers(row[:2])), caps)
            steps = replay(*caps)
            self.assertEqual(numbers(row[2].split("/")), [s.simulated_fill.quantity for s in steps])
            self.assertEqual(numbers(row[-2:]), [sum(s.simulated_fill.debit for s in steps), net(steps)])

    def test_reservations_release_only_the_unused_amount(self):
        rows = table("docs/decision-replay.md", "Decision")
        self.assertEqual(len(rows), len(WINDOWS))
        spent = 0
        for row, window, step in zip(rows, WINDOWS, replay(*BASE)):
            displayed, arrived = (sum(x.quantity for x in book if x.price <= LIMIT)
                                  for book in (window.decision_asks, window.arrival_asks))
            fill = step.simulated_fill
            self.assertEqual(row[0], window.trial)
            self.assertEqual(numbers(row[1:]), [WALLET - CASH_BUFFER - spent, BASE[0] - spent,
                                               displayed, step.requested, step.requested * (LIMIT + FEE),
                                               arrived, fill.quantity, fill.debit])
            spent += fill.debit


if __name__ == "__main__":
    unittest.main()
