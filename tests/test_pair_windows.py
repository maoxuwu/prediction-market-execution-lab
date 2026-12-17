"""Executable limits of the historical two-leg exercise."""

import random
import shutil
import unittest
from decimal import Decimal
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory

from marketlab.ledger import Fill, Ledger
from research.pair_windows import DATA, Pair, Quote, floor_mills, load
from research.rebuild_pairs import measure


def book(ms, ask, shares=50):
    return Quote(ms, ask - 1, ask, ms, 100 * shares)


def screen(a, b, stop=2000):
    return measure("day", "race", stop, a, b)[0]


class Exposure(unittest.TestCase):
    def test_quantity_age_expires_before_price_and_before_next_message(self):
        a = [book(0, 500), Quote(890, 480, 500, 0, 5000)]
        b = [book(990, 480)]
        w = screen(a, b)
        self.assertEqual((w.start, w.end, w.joint_ms), (990, 1001, 11))
        self.assertEqual(w.cheap_ms, 901)
        self.assertEqual(w.cheap_depth_ms, 11)
        self.assertEqual(Pair(w, a, b).inspect(11), ("unknown", "shown"))

    def test_equal_time_changes_do_not_create_a_phantom_trade(self):
        a = [book(0, 650), book(100, 390)]
        b = [book(0, 400), book(100, 600)]
        self.assertEqual(screen(a, b).cheap_ms, 0)

    def test_new_pair_can_fit_combined_cap_but_break_one_limit(self):
        a = [book(0, 500), book(10, 400)]
        b = [book(0, 480), book(10, 575)]
        w = screen(a, b, 11)
        self.assertEqual((w.episodes, w.joint_ms), (1, 11))
        self.assertEqual(Pair(w, a, b).inspect(10), ("shown", "higher"))
        self.assertEqual(Pair(w, a, b).inspect(11), ("censored", "censored"))

    def test_against_a_millisecond_clock_with_resets_and_gaps(self):
        rng = random.Random(29)
        stop = 2200

        def generate():
            return [
                book(t, rng.choice([200, 500, 600]), rng.choice([49, 50, 51]))
                if rng.random() < 0.9
                else Quote(t, -1, -1, -1, 0)
                for t in sorted(rng.sample(range(stop), 6))
            ]

        for _ in range(12):
            a, b = generate(), generate()
            w = screen(a, b, stop)
            totals = [0] * 6
            path = []
            for t in range(stop):
                legs = [
                    next((q for q in reversed(x) if q.ms <= t), None) for x in (a, b)
                ]
                fresh = all(q and q.bid > 0 and t - q.ms <= 1000 for q in legs)
                known = fresh and all(
                    q.size_ms >= 0 and t - q.size_ms <= 1000 for q in legs
                )
                enough = known and all(q.size >= 5000 for q in legs)
                cheap = fresh and sum(q.ask for q in legs) <= 980
                row = (fresh, known, enough, cheap, known and cheap, enough and cheap)
                totals = [u + v for u, v in zip(totals, row)]
                path.append(row[-1])
            self.assertEqual(tuple(totals), w[3:9])
            self.assertEqual(sum(1 for key, _ in groupby(path) if key), w.episodes)


class Study(unittest.TestCase):
    def test_all_first_detections_including_the_later_counterexample(self):
        windows, pairs = load()
        self.assertEqual((len(windows), sum(w.cheap_ms > 0 for w in windows)), (56, 8))
        self.assertEqual([p.window.joint_ms for p in pairs], [44, 224, 6, 344])
        for p in pairs:
            length = p.window.end - p.window.start
            self.assertEqual(p.inspect(length - 1), ("shown", "shown"))
            self.assertNotEqual(p.inspect(length), ("shown", "shown"))
            self.assertNotEqual(p.inspect(1000), ("shown", "shown"))
        self.assertEqual(
            [p.inspect(250) for p in pairs],
            [
                ("shown", "higher"),
                ("shown", "short"),
                ("higher", "shown"),
                ("shown", "shown"),
            ],
        )
        self.assertEqual(pairs[-1].inspect(344), ("short", "shown"))
        self.assertEqual(pairs[-1].inspect(1000), ("short", "short"))
        self.assertEqual(pairs[-1].inspect(0, 100), ("short", "short"))

    def test_reject_missing_leg_and_bad_arguments(self):
        p = load()[1][0]
        for delay, n in ((True, 50), (-1, 1), (1001, 1), (100, 0), (0, 2.5)):
            with self.assertRaises(ValueError):
                p.inspect(delay, n)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for file in DATA.glob("pair_*"):
                shutil.copyfile(file, root / file.name)
            path = root / "pair_quotes.csv"
            path.write_text(
                "\n".join(s for s in path.read_text().splitlines() if ",A," not in s)
            )
            with self.assertRaises(ValueError):
                load(root)

    def test_floor_matches_independent_contract_settlements(self):
        a, b = 850, 90

        def realized(x, y, u, v):
            ledger = Ledger(Decimal(100))
            if x:
                ledger.apply(Fill("1", "A", "NO", x, Decimal("0.850")))
            if y:
                ledger.apply(Fill("2", "B", "NO", y, Decimal("0.090")))
            ledger.settle("A", u)
            ledger.settle("B", v)
            return ledger.realized_pnl * 1000

        for x in (0, 2, 50):
            for y in (0, 2, 50):
                self.assertEqual(
                    floor_mills(a, b, x, y),
                    min(
                        realized(x, y, u, v)
                        for u, v in [("YES", "NO"), ("NO", "YES"), ("NO", "NO")]
                    ),
                )
        self.assertEqual(floor_mills(a, b, 50, 2), -40680)
        self.assertEqual(realized(50, 50, "YES", "YES"), -47000)
        with self.assertRaises(ValueError):
            floor_mills(a, b, 50, None)  # lost reply


if __name__ == "__main__":
    unittest.main()
