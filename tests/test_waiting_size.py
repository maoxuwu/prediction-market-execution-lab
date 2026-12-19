"""Missing reports, known small offers and later quantity are different states."""

from collections import Counter, defaultdict
import csv
from pathlib import Path
import tempfile
import unittest

from research import waiting, waiting_size as sizes
from research.waiting_book import MIN_SIZE, Offer, Update


def quote(ask, size=MIN_SIZE, stamp=500):
    return Offer(2000, ask, size, stamp if size is not None else None, None)


def path():
    return [quote(5000, None)] + [None] * 60


def update(t, size, receipt=None):
    received = t if receipt is None else receipt
    return [
        Update(t, received, True, True, 3000, 5000, False, 5000, size),
        Update(t, received, False, True, 5000, 7000, True, 5000, size),
    ]


class WaitingForSize(unittest.TestCase):
    def test_first_attempt_consumes_the_opportunity(self):
        q = path()
        q[1], q[2] = quote(4900), quote(4950)
        q[3] = q[4] = quote(4800)
        # The new ask fits the initial cap, but exceeds the submitted limit.
        self.assertEqual(sizes.attempt(q, 0), sizes.Trial(1))
        self.assertEqual(sizes.attempt(q, 0, -200).second, 3)
        self.assertTrue(sizes.attempt(q, 0, -200).shown)

    def test_exact_deadline_and_strict_new_observation(self):
        q = path()
        q[55], q[56], q[60] = quote(5000), quote(5000, stamp=55_000), quote(5100)
        self.assertEqual(sizes.attempt(q, 0), sizes.Trial(55, True, False, False))
        q[56] = quote(5000, stamp=55_001)
        self.assertTrue(sizes.attempt(q, 0).fresh)
        q[55] = None
        self.assertIsNone(sizes.attempt(q, 0).second)

    def test_slow_can_succeed_when_fast_fails(self):
        q = path()
        q[1] = q[6] = quote(5100)
        self.assertIsNone(sizes.attempt(q, 0).second)
        self.assertEqual(sizes.attempt(q, 0, 100), sizes.Trial(1, False, False, True))

    def test_unknown_is_distinct_from_positive_but_too_small(self):
        # Only the YES ask has a mirrored quantity. The NO ask is the other level.
        res = sizes.count_hour({"x": update(299_000, MIN_SIZE - 1)})
        self.assertEqual((res["unknown"], res["short"], res["ready"]), (1, 1, 0))
        with self.assertRaises(ValueError):
            sizes.attempt([quote(5000, MIN_SIZE - 1)], 0)

    def test_late_message_cannot_supply_size_at_the_start(self):
        first = update(299_000, 0) + update(299_500, MIN_SIZE, receipt=300_000)
        rows = sizes.count_hour({"x": first})
        self.assertEqual(rows["unknown"], 2)
        self.assertEqual((rows["tries"], rows["shown"], rows["new"]), (1, 1, 0))

    def test_original_denominators_and_follow_up(self):
        totals = defaultdict(Counter)
        offered = Counter()
        with waiting.DATA.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["check"] == "base" and row["policy"] == "wait":
                    offered[row["clock"]] += int(row["starts"])
        with sizes.DATA.with_name("waiting_hours.csv").open(newline="", encoding="utf-8") as f:
            scheduled = {r["clock"]: (r["sample"], int(r["contracts"]) * 22)
                         for r in csv.DictReader(f)}
        for sample, clock, row in sizes.load():
            group, checks = scheduled.pop(clock)
            self.assertEqual(group, sample)
            self.assertEqual(row["ready"], offered[clock])
            self.assertLessEqual(row["ready"] + row["short"] + row["unknown"], checks)
            totals[sample].update(row)
        self.assertFalse(scheduled)
        for sample, expected in (
            ("primary", (144, 0, 237, 57, 52, 6, 45, 16, 12, 58, 53)),
            ("challenge", (150, 0, 166, 69, 56, 15, 55, 7, 6, 75, 62)),
            ("reference", (2, 0, 5, 2, 2, 0, 1, 1, 1, 3, 3)),
        ):
            self.assertEqual(tuple(totals[sample][k] for k in sizes.COUNTS), expected)

    def test_reject_duplicate_or_inconsistent_cells(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cells.csv"
            lines = sizes.DATA.read_text(encoding="utf-8").splitlines()
            with self.assertRaises(ValueError):
                path.write_text("\n".join(lines[:2] + lines[1:2]), encoding="utf-8")
                list(sizes.load(path))
            with self.assertRaises(ValueError):
                bad = lines[1].split(",")
                bad[sizes.HEADER.index("new")] = "999"
                path.write_text(lines[0] + "\n" + ",".join(bad), encoding="utf-8")
                list(sizes.load(path))


if __name__ == "__main__":
    unittest.main()
