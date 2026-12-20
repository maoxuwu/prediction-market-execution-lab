"""Boundary, source and end-to-end checks for the UK by-election replay."""

import unittest
from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal, localcontext
from statistics import fmean

from research import rebuild_retention as rebuild
from research import retention as study


class Timing(unittest.TestCase):
    def setUp(self):
        self.target = study.Seat(56, date(2016, 10, 1), .1, 1)
        self.prior = [study.Seat(55, date(2012, 2, 1) + timedelta(days=j), .1, j % 2)
                      for j in range(8)]

    def test_equal_margins_and_minimum(self):
        self.assertEqual(study.forecast(iter(self.prior), .1), (8, .5, .5))
        with self.assertRaises(ValueError):
            study.forecast(self.prior[1:] + [self.prior[1]], .1)

    def test_two_seats_share_the_day_before_weighting(self):
        day = self.prior[0]
        batch = [replace(day, margin=.2, held=1), day]
        n, base, weighted = study.forecast(batch + self.prior[1:], .1)
        self.assertEqual(n, 8)
        self.assertAlmostEqual(base, (1 + .5 + 4) / 10)
        self.assertAlmostEqual(weighted, (1 + 8 * (.25 + 4) / (.75 + 7)) / 10)

    def test_strict_cutoff_same_day_and_future(self):
        def replay(age):
            extra = replace(self.target, day=self.target.day - timedelta(days=age), held=0)
            return next(p for p in study.replay([self.target, extra] + self.prior)
                        if p.seat == self.target)

        for age in (-1, 0, 14):
            self.assertEqual(replay(age).base, .5)
        self.assertAlmostEqual(replay(15).base, 5/11)

    def test_no_target_label_in_forecast(self):
        def estimate(y):
            p, = study.replay(self.prior + [replace(self.target, held=y)])
            return p.base, p.weighted
        self.assertEqual(estimate(0), estimate(1))

    def test_validation(self):
        for value in (0, 1.1, float("nan")):
            with self.assertRaises(ValueError):
                replace(self.target, margin=value)
        with self.assertRaises(ValueError):
            study.replay(self.prior, "other")
        with self.assertRaises(ValueError):
            study.replay(self.prior + [self.target, replace(self.target, parliament=57)])

    def test_daily_not_seat_weight(self):
        a = study.Prediction(self.target, 8, 1, 0)
        b = study.Prediction(replace(self.target, day=date(2016, 11, 12)), 9, 0, 1)
        loss = study.score([a, a, a, b])
        self.assertEqual((loss.days, loss.seats), (2, 4))
        self.assertEqual((loss.base, loss.weighted), (.5, .5))
        self.assertEqual(loss.change(.5), -.25)
        with self.assertRaises(ValueError):
            study.score([replace(a, weighted=float("nan"))])
        with self.assertRaises(ValueError):
            study.score(iter(()))
        for value in (-.1, 1.1, float("nan")):
            with self.assertRaises(ValueError):
                loss.change(value)


class Historical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = study.load()

    def test_panel_and_order(self):
        self.assertEqual((len(self.rows), len({s.day for s in self.rows})), (58, 45))
        pred = study.replay(self.rows)
        self.assertEqual(len(pred), 38)
        self.assertEqual(sum(p.seat.held for p in pred), 21)
        self.assertEqual(pred, study.replay(reversed(self.rows)))
        self.assertTrue(all(min(p.base, p.weighted) > .5 for p in pred))

    def test_all_three_full_periods(self):
        expected = {
            "ignore": (.260105168285, .265586076461, .004036385659),
            "target": (.237830455931, .239535473779, .000408235443),
            "refit": (.245277569162, .248453884100, .000559545958),
        }
        for mode, values in expected.items():
            s = study.score(study.replay(self.rows, mode))
            self.assertEqual((s.days, s.seats), (30, 38))
            for a, b in zip((s.base, s.weighted, s.linear), values, strict=True):
                self.assertAlmostEqual(a, b, delta=6e-13)
            self.assertGreater(s.quadratic, 0)
            self.assertAlmostEqual(s.weighted - s.base, s.change(1))

    def test_non_entry_treatment(self):
        original, target, refit = [study.replay(self.rows, m)
                                   for m in ("ignore", "target", "refit")]
        for a, b, c in zip(original, target, refit, strict=True):
            if a.seat.day == study.NO_ENTRY:
                self.assertAlmostEqual(a.base, .817460317460)
                self.assertAlmostEqual(a.weighted, .884035112682)
                self.assertEqual((b.base, b.weighted), (0, 0))
            else:
                self.assertEqual(a, b)
            if (a.seat.day - study.NO_ENTRY).days <= 14:
                self.assertEqual(b, c)
            else:
                self.assertEqual(c.prior_days, b.prior_days - 1)

    def test_score_omissions_leave_predictions_frozen(self):
        for mode, count in (("ignore", 0), ("target", 7), ("refit", 10)):
            drops = study.leave_one_day(study.replay(self.rows, mode))
            self.assertEqual(len(drops), 30)
            self.assertEqual(sum(s.linear < 0 for s in drops.values()), count)
            self.assertEqual([day for day, s in drops.items() if s.change(1) < 0],
                             [date(2021, 12, 16)] if count else [])
            if not count:
                self.assertGreater(min(s.linear for s in drops.values()), .000422)

    def test_direct_blend_losses_in_decimal(self):
        for mode in ("ignore", "target", "refit"):
            pred = study.replay(self.rows, mode)
            s = study.score(pred)
            for weight in ("0", ".01", ".25", ".5", "1"):
                by_day = defaultdict(list)
                with localcontext() as ctx:
                    ctx.prec = 48
                    w = Decimal(weight)
                    for row in pred:
                        estimate = (1 - w) * Decimal(row.base) + w * Decimal(row.weighted)
                        by_day[row.seat.day].append((estimate - row.seat.held) ** 2)
                    direct = fmean(sum(v)/len(v) for v in by_day.values())
                self.assertAlmostEqual(direct - s.base, s.change(float(w)), delta=2e-16)


def example(entries=((4, 28), (1, 60), (0, 12)), total=100, gap=32):
    def row(party, votes):
        link = f'<a href="/political-parties/{party}">A</a>' if party else "Ind"
        return (f'<tr><td>Unused</td><td class="party party-99">{link}</td>'
                f'<td class="number">{votes:,}</td><td>–</td></tr>')
    return ('<h1>By-election for the constituency of Test on 10 May 2016</h1>'
            '<a href="/parliament-periods/56">56</a>'
            '<a href="/constituency-areas/7">7</a>'
            '<a rel="prev" href="/elections/65">Earlier</a>'
            f'<p>invalid vote count of 10 and valid vote count of {total}.</p>'
            f'<p>majority of {gap} votes</p>'
            '<table>' + ''.join(row(*e) for e in entries) + '</table>')


class Source(unittest.TestCase):
    def test_order_and_links(self):
        r = rebuild.record(example(), 999, 56, True)
        self.assertEqual((r["party"], r["valid"], r["gap"], r["prev"]), ("1", 100, 32, 65))
        self.assertEqual(r["present"], "1.4")
        independent = rebuild.record(example(((0, 558), (3, 542)), 1100, 16), 999, 56, True)
        self.assertEqual(independent["party"], "ind")

    def test_reject_conflicting_records(self):
        for doc in (example(total=101), example(gap=31), example().replace("party ", "p "),
                    example().replace("/parliament-periods/56", "/parliament-periods/57")):
            with self.assertRaises(ValueError):
                rebuild.record(doc, 999, 56, True)

    def test_check_opening(self):
        b = rebuild.record(example(), 999, 56, True)
        ge = dict(b, kind="ge", eid=65, day="2015-05-07", party="1")
        self.assertEqual(rebuild.pair(b, ge), (56, "2016-05-10", "0.320000000000000", 1))
        for args in (dict(area=8), dict(day="2015-05-06"), dict(eid=66), dict(party="ind")):
            with self.assertRaises(ValueError):
                rebuild.pair(b, dict(ge, **args))

    def test_two_discrepancies_are_narrowly_scoped(self):
        a = example(((3, 14987), (2, 4497), (1, 3997)), 22581, 9590)
        a = a.replace("10 May", "5 May").replace("areas/7", "areas/494")
        self.assertEqual(rebuild.record(a, 3932, 56, True)["party"], "3")
        b = example(((1, 17570), (8, 4426)) + tuple((j, 1067) for j in range(9, 15))
                    + ((15, 1073),), 32834, 13144)
        b = b.replace("10 May", "8 December").replace("areas/7", "areas/502")
        self.assertEqual(rebuild.record(b, 3937, 56, True)["party"], "1")
        for text in (a, b):
            with self.assertRaises(ValueError):
                rebuild.record(text, 999, 56, True)


if __name__ == "__main__":
    unittest.main()
