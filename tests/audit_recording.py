"""Slower regression check for the published study. Run separately from unit tests."""

from decimal import Decimal as D
import unittest
from unittest.mock import patch

from marketlab.recording import Summary, census
from marketlab.replay import replay
from test_documentation import numbers, table


class CensusTests(unittest.TestCase):
    def checked_replay(self, total, per_trial, tape):
        """Check each path against a share-by-share integer model of the four trials."""
        steps = replay(total, per_trial, tape)
        # All four passes arrived on time. Each trial appears once and
        # only Otter spans two eligible prices. No sweep or Fill arithmetic
        # is used to calculate the reference request, cost or remaining cash.
        cash = min(total, 27) * 100
        self.assertEqual(len(steps), 4)
        for window, step, displayed in zip(tape, steps, (11, 26, 19, 3)):
            requested = 0
            while requested < displayed and 90 * (requested + 1) <= min(cash, 100 * per_trial):
                requested += 1
            prices = sorted(int(level.price * 100) + 2
                            for level in window.arrival_asks if level.price <= D(".88")
                            for _ in range(level.quantity))
            taken = prices[:requested]
            cash -= sum(taken)
            fill = step.simulated_fill
            self.assertEqual((step.requested, fill.quantity, fill.debit * 100),
                             (requested, len(taken), sum(taken)))
        self.paths += 1
        return steps

    def test_prefix_and_independent_price_tiers(self):
        sizes = table("docs/identification.md", "Arrival model")
        ambiguity = table("docs/identification.md", "Extra arrival data")
        self.assertEqual(len(sizes), 2)
        self.assertEqual(len(ambiguity), 8)
        for tiers in (False, True):
            with self.subTest(independent_tiers=tiers), patch("marketlab.recording.replay", self.checked_replay):
                self.paths = 0
                report = census(by_tier=tiers)
                self.assertEqual(self.paths, 2 * report["worlds"])
                fields, bits = report["fields"], report["bits"]
                counts = tuple(report[k] for k in ("worlds", "logs", "exact", "both_worlds"))
                self.assertEqual(numbers(sizes[int(tiers)][1:]), [*counts[:3], fields["Log alone"].conflicts])
                self.assertEqual({row[0] for row in ambiguity}, set(fields))
                for label, prefix, separate, width in ambiguity:
                    summary = fields[label]
                    self.assertEqual(summary.conflicts, int(separate if tiers else prefix))
                    if tiers:
                        self.assertEqual(summary.widest, D(width))
                if tiers:
                    self.assertEqual(counts, (172800, 4045, 2757, 100265))
                    self.assertEqual(fields["All four sizes"], Summary(18, D(".62"), 134320))
                    best = {"Otter >= 8": 54}
                else:
                    self.assertEqual(counts, (25920, 1157, 832, 9702))
                    self.assertEqual(fields["All four sizes"], Summary(0, D(0), 25920))
                    best = {"Heron >= 8": 2, "Heron >= 9": 2}
                self.assertEqual(fields["All four books"], Summary(0, D(0), report["worlds"]))
                self.assertEqual(fields["Log alone"].widest, D("1.38"))
                self.assertEqual(fields["Heron + Otter books"].widest, D("1.20"))
                self.assertEqual(len(bits), 59)
                self.assertEqual({k: n for k, n in bits.items() if n == min(bits.values())}, best)


if __name__ == "__main__":
    unittest.main()
