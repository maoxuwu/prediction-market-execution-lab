import unittest
from datetime import datetime, timezone
from decimal import Decimal as D
from statistics import mean

from research import rebuild_seoul as tally
from research import rebuild_seoul_book as books
from research import seoul as s


class TurnoutTest(unittest.TestCase):
    def test_remaining_voters(self):
        self.assertEqual(s.project(40, [(20, 60)]), [70])
        self.assertEqual(s.project(100, [(20, 60)]), [100])
        for bad in [[], [(80, 70)], [(100, 100)], [(40, 101)]]:
            with self.assertRaises(ValueError):
                s.project(60, bad)

    def test_boundary_and_missing_middle(self):
        self.assertEqual([s.band(x) for x in [49.99, 50, 55, 60, 65]], [0, 1, 2, 3, 4])
        pts = [58, 65, 66]
        self.assertEqual(s.value([mean(pts)]), 1)
        loss, floor, mass = s.loss(pts, 63)
        self.assertEqual((floor, mass), (1.5, 0))
        self.assertAlmostEqual(loss, 14 / 9)
        self.assertEqual(s.loss([51, 51], 63), (2, 2, 0))
        self.assertEqual(s.loss([63, 66], 63), (0.5, 0, 0.5))

    def test_two_price_switches(self):
        old = s.project(9.02, s.DAY_ONE)
        new = s.project(9.93, s.DAY_ONE)
        for w, before, after in [
            (0, "YES", "YES"),
            (3, "wait", "YES"),
            (s.day_one_width(), "wait", "wait"),
            (6.5, "NO", "wait"),
        ]:
            self.assertEqual(
                [s.choose(s.value(x, w), s.MAY[0]) for x in [old, new]], [before, after]
            )
        self.assertEqual(s.choose(s.value(old, 3), s.MAY[0], D(0)), "YES")
        self.assertAlmostEqual(s.day_one_width(), 5.3790277382)

    def test_one_cent_higher_and_reverse_switch(self):
        q = s.MAY[0]
        new = s.project(9.93, s.DAY_ONE)
        old = s.project(9.02, s.DAY_ONE)
        self.assertEqual(s.choose(s.value(new, 3), q._replace(yes=350)), "wait")
        self.assertEqual(s.choose(s.value(new, 3), q, D(0)), "YES")
        for width, a, b in [(6.4, "wait", "wait"), (6.6, "NO", "wait"), (6.8, "NO", "NO")]:
            self.assertEqual(s.choose(s.value(old, width), q), a)
            self.assertEqual(s.choose(s.value(new, width), q), b)

    def test_strict_indifference(self):
        for p in [D(".232304"), D(".368976")]:
            self.assertEqual(s.choose(p, s.MAY[0]), "wait")
            for u in [9.02, 9.93]:
                pts = s.project(u, s.DAY_ONE)
                root = s.crossing(pts, float(p))
                self.assertGreater(s.value(pts, root - 1e-5), float(p))
                self.assertLess(s.value(pts, root + 1e-5), float(p))
        with self.assertRaises(ValueError):
            s.crossing([59, 61, 64], 0.4)
        with self.assertRaises(ValueError):
            s.value([61], float("nan"))

    def test_no_future_finals_or_assumed_2026_precision(self):
        rows = s.load()
        past = {k: v for k, v in rows.items() if k[0] < 2026}
        self.assertEqual(s.june_forecasts(rows), s.june_forecasts(past))
        for k in rows:
            if k[0] == 2026:
                rows[k] = object()
        w, old, new = s.june_forecasts(rows)
        self.assertAlmostEqual(w, 8.3833583, places=6)
        self.assertLess(mean(old), 60)
        self.assertGreater(mean(new), 60)
        for pts in (old, new):
            self.assertEqual(s.value(pts), 2 / 3)
            self.assertEqual(s.choose(s.value([mean(pts)], w), s.JUNE[0]), "NO")

    def test_calendar_weighting(self):
        rows = s.load()
        a, b = s.fold(rows, 2022), s.fold(rows, 2026)
        self.assertEqual((a.n, a.missed, b.n, b.missed, b.right_mean_zero), (16, 16, 15, 7, 5))
        self.assertGreater(a.mae, a.frozen_mae)
        self.assertLess(b.mae, b.frozen_mae)
        self.assertAlmostEqual((a.floor + b.floor) / 2, 1.2875)
        self.assertGreater(a.floor + b.floor, a.frozen_score + b.frozen_score)
        self.assertAlmostEqual((a.mass + b.mass) / 2, 13 / 90)
        self.assertAlmostEqual(a.score, 1.875)
        self.assertAlmostEqual(b.score, 14 / 15)

    def test_missing_region_and_a_second_historical_bound(self):
        rows = {k: v for k, v in s.load().items() if k[0] <= 2022}
        lower, leave = s.regional_floor(rows)
        capped, weakest = s.regional_floor(rows, 15)
        self.assertGreater(lower, 3.839)
        self.assertLess(leave, 3.074)
        self.assertGreater(capped, 5.024)
        self.assertGreater(weakest, 4.219)
        del rows[2022, "광주광역시", "original"]
        with self.assertRaises(ValueError):
            s.regional_floor(rows)

    def test_2014_vintage_sensitivity(self):
        disputed = ((3.82, 58.3), *s.DAY_ONE[1:])
        self.assertEqual(s.choose(s.value(s.project(9.93, disputed), 3), s.MAY[0]), "wait")
        official = s.history(s.load(), 2026, s.SEOUL)
        precise = [(x, f) for (x, _), (_, f) in zip(s.DAY_ONE, official)]
        self.assertEqual(s.choose(s.value(s.project(9.93, precise), 3), s.MAY[0]), "YES")

    def test_pool_before_division(self):
        inputs = [
            ("경상북도", "군위군", "관내사전투표", 10, 10),
            ("경상북도", "군위군", "선거일투표", 90, 40),
            ("대구광역시", "중구", "관내사전투표", 90, 88),
            ("대구광역시", "중구", "선거일투표", 210, 122),
            ("경상북도", "다른군", "관내사전투표", 20, 20),
            ("경상북도", "다른군", "선거일투표", 80, 30),
        ]
        self.assertIn(
            (2022, "aligned", "대구광역시", "25.00000000", "65.00000000"),
            list(tally.rates(inputs, 2022)),
        )


class BookTest(unittest.TestCase):
    def test_no_backfill_at_the_cut(self):
        def row(t, r):
            return 0, dict(
                timestamp=datetime.fromtimestamp(t, timezone.utc),
                timestamp_received=datetime.fromtimestamp(r, timezone.utc),
                event_type="price_change",
            )

        y, n = books.visible([row(1, 1), row(2, 3), row(3, 3)], 3000)
        self.assertEqual((len(y), len(n)), (1, 0))
        with self.assertRaises(ValueError):
            books.visible([row(2, 1)], 3000)

    def test_conflict_in_image_batch(self):
        image = dict(event_type="book", bids='[["0.26","5"]]', asks='[["0.34","6"]]')
        update = dict(
            event_type="price_change",
            side="SELL",
            price=D(".34"),
            size=6,
            best_bid=D(".26"),
            best_ask=D(".34"),
        )
        stamp = (15, 10)
        rows = [(stamp, image), (stamp, update)]
        self.assertEqual(books.depth(rows)[1], D(".34"))
        with self.assertRaises(ValueError):
            books.depth(rows + [(stamp, dict(update, size=7))])

    def test_price_refresh_does_not_refresh_size(self):
        at, second, fifth = s.MAY
        self.assertIsNone(s.outcome("YES", at, second))
        self.assertEqual(s.outcome("YES", at, second, strict=False), (D("3.25512"), D("-1.74488")))
        self.assertIsNone(s.outcome("YES", at, fifth, strict=False))
        self.assertIsNone(s.outcome("NO", at, second, strict=False))
        self.assertIsNone(s.outcome("YES", at, second._replace(yes=350), strict=False))

    def test_waiting_can_buy_the_same_shares_for_less(self):
        old = s.value(s.project(9.02, s.DAY_ONE), 3)
        new = s.value(s.project(9.93, s.DAY_ONE), 3)
        self.assertIsNone(s.first_attempt(old, 21))
        self.assertEqual(s.first_attempt(old, 22), (21, 320, D("1.64352")))
        self.assertEqual(s.first_attempt(new), (0, 340, D("1.74488")))
        self.assertEqual(s.first_attempt(D(".358844")), s.first_attempt(old))
        self.assertEqual(s.first_attempt(D(".36")), (20, 330, D("1.64352")))
        self.assertIsNone(s.first_attempt(D(".348704")))
        self.assertIsNone(s.first_attempt(D("0")))
        with self.assertRaises(ValueError):
            s.first_attempt(new, 241)

    def test_do_not_rearm_a_failed_attempt(self):
        from unittest.mock import patch

        with patch.object(s, "MAY_RUNS", ((0, 1, 340), (2, 9, 320))):
            self.assertEqual(s.first_attempt(D(".40")), (0, 340, None))
        with patch.object(s, "MAY_RUNS", ((0, 1, 340), (1, 2, 350), (2, 9, 320))):
            self.assertEqual(s.first_attempt(D(".40")), (0, 340, None))

    def test_other_side_can_lose(self):
        self.assertIsNone(s.outcome("YES", *s.JUNE, strict=False))
        self.assertIsNone(s.outcome("NO", *s.LATER))
        self.assertEqual(s.outcome("NO", *s.JUNE, strict=False), (D("-3.048"), D("1.952")))
        self.assertEqual(s.outcome("NO", *s.LATER, strict=False), (D("-3.09758"), D("1.90242")))
