"""Recompute numeric claims in the public tables. Formatting may change."""

from decimal import Decimal
from pathlib import Path
import unittest

from marketlab.bounds import BASE, RAISED, net, tier_example
from marketlab.demo import run
from marketlab.replay import CAPS, FEE, LIMIT, WALLET, CASH_BUFFER, WINDOWS, replay
from research import cent_bids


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

    def test_one_sale_through_five_prices(self):
        rows = table("docs/cent-bids.md", "Effective YES price")
        levels, total = rows[:-1], rows[-1]
        quantity = proceeds = Decimal(0)
        for price, size, cash in levels:
            cents, q, value = numbers([price.rstrip("¢"), size, cash])
            self.assertEqual(cents * q, value * 100)
            quantity += q
            proceeds += value
        self.assertEqual(numbers([v.strip("*") for v in total[1:]]), [quantity, proceeds])
        self.assertEqual([quantity, proceeds], numbers(["11533.16", "151.1316"]))

    def test_cent_bids_against_the_panel(self):
        rows = table("docs/cent-bids.md", "Start (UTC)")
        tokens = cent_bids.load()
        self.assertEqual([row[0] for row in rows], sorted({t.day for t in tokens}))
        for day, events, active, *published in rows:
            group = [t for t in tokens if t.day == day]
            self.assertEqual(int(events), len({t.event for t in group}))
            self.assertEqual(int(active), sum(t.eligible == 1 for t in group))
            results = [cent_bids.replay(group, b, front=f, screen=True)
                       for b in (1, 2) for f in (False, True)]
            dollars = [Decimal(r.net) / (100 * cent_bids.UNIT) for r in results]
            self.assertEqual(numbers(published), [round(x, 2) for x in dollars])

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


class RunoffTables(unittest.TestCase):
    def test_known_costs_and_alternate_outcome(self):
        from research import runoff as r

        reports = r.reports()
        quotes, depth = r.books()
        attempts = r.replay(reports, quotes, depth, Decimal(".01"), ("A",))

        def signed(amount):
            return ("+" if amount >= 0 else "-") + f"${abs(amount):.2f}"

        prefix = []
        outlay = shares_yes = shares_no = Decimal(0)
        for a in attempts[:5]:
            outlay += a.cost + a.fee
            if a.intent.key[1] == "YES":
                shares_yes += a.filled
            else:
                shares_no += a.filled
            h, m = divmod(21 * 60 + a.second // 60, 60)
            prefix.append([f"{h:02}:{m:02}", f"${outlay:.2f}",
                           signed(shares_yes - outlay), signed(shares_no - outlay)])
        printed = table("docs/runoff.md", "UTC")
        self.assertEqual([[row[0], *row[2:]] for row in printed], prefix)
        self.assertEqual(r.settlement(attempts[:5], "Bmargin"), shares_no - outlay)

    def test_comparisons_on_identical_samples(self):
        from research import runoff as r

        reports = r.reports()
        quotes, depth = r.books()
        scores = table("docs/runoff.md", "Universe")
        for row, universe in zip(scores, (("A",), r.MARKETS)):
            count, loss = r.brier(reports, quotes, universe)
            self.assertEqual(row[1], f"{count} / {len(r.TIMES)*len(universe)}")
            self.assertEqual([s.strip("*") for s in row[2:]], [f"{v:.5f}" for v in loss])
        self.assertEqual(len(scores), 2)


if __name__ == "__main__":
    unittest.main()
