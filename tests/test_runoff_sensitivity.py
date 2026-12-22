"""Regressions for the retrospective Colombia counterexamples."""
import io
import unittest
from contextlib import redirect_stdout
from decimal import Decimal as D
from itertools import product
from pathlib import Path
from statistics import fmean

from research import runoff as r
from research import runoff_attribution as a
from research import runoff_sensitivity as s

YES, NO = ("A", "YES"), ("A", "NO")
LOW, HIGH = a.RATES


class TimingTests(unittest.TestCase):
    def test_strict_first_count_and_no_admissible_count(self):
        first = r.Report(30, 100, 4, 5000)
        self.assertEqual(s.first_count([first], lag=30), 120)
        with self.assertRaises(ValueError):
            s.first_count([r.Report(0, 0, 0, 0)])
        for bad in (-.01, 1.01, float("nan")):
            with self.assertRaises(ValueError):
                r.forecast(first, margin_floor=bad)
            with self.assertRaises(ValueError):
                s.blended(60, {}, {"A": .5}, bad)

    def test_missing_side_stays_unavailable_and_future_quote_cannot_anchor(self):
        model = {"A": .9}
        quotes = {NO: r.Quote(6500, 7500, 58_999, 0)}
        value = s.blended(60, quotes, model, .5)
        self.assertEqual(value, {"A": D(".6")})
        self.assertIsNone(r.select(60, quotes, value, {}, D(100), LOW))
        quotes[YES] = r.Quote(1000, 3000, 59_000, 0)
        self.assertEqual(s.blended(60, quotes, model, .5), value)
        quotes[YES] = r.Quote(1000, 3000, 58_999, 0)
        self.assertEqual(s.blended(60, quotes, model, .5), {"A": D(".55")})
        self.assertEqual(s.blended(120, quotes, model, .5), {})


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.quotes, cls.depth = r.books()
        cls.streams = a.streams(r.reports())
        cls.valid = cls.streams["V"]
        cls.cut = s.first_count(cls.valid)

    def winner(self, policy, floor, rate=LOW):
        return r.replay(self.streams[policy], self.quotes, self.depth, rate, ("A",),
                        valuation=s.rule(margin_floor=floor))

    def portfolio(self, weight, rate=LOW, *, switch=None, lag=30, start=r.TIMES[0]):
        return r.replay(self.valid, self.quotes, self.depth, rate, start=start, lag=lag,
                        valuation=s.rule(weight, switch=switch))

    def test_floor_changes_three_no_buys_and_unblocks_an_invalid_edit(self):
        for fee in a.RATES:
            base = self.winner("F", .01, fee)
            self.assertEqual(self.winner("F", .005, fee), base)
            for key in ("R", "V"):
                self.assertEqual(self.winner(key, .01, fee), base)
            valid = self.winner("V", .005, fee)
            reset = self.winner("R", .005, fee)
            self.assertEqual(valid, base[:-3])
            self.assertEqual([(x.second, x.intent.key) for x in base[-3:]],
                             [(4080, NO), (4680, NO), (5280, NO)])
            self.assertEqual(reset[:-1], valid)
            x = reset[-1]
            self.assertEqual((x.second, x.intent.key, x.filled), (4740, NO, 50))
            self.assertEqual(r.visible(self.streams["R"], 4740).votes, 0)
        self.assertEqual(a.spent(self.winner("R", .005)[-1:]), D(".807872"))
        self.assertEqual(s.net(self.winner("V", .005)), D("8.51982112"))
        self.assertEqual(self.winner("V", .0071), self.winner("F", .01))
        self.assertEqual(self.winner("V", .007)[:9], self.winner("F", .01)[:9])
        self.assertEqual(self.winner("V", .007)[9].second, 4800)

    def test_static_probability_cannot_match_both_decisions(self):
        path = self.winner("V", .005)

        def choose(t, p):
            prefix = [x for x in path if x.second < t]
            last = {x.intent.key: x.second for x in prefix}
            cash = D(1000) - a.spent(prefix) - a.held(prefix)
            choice = r.select(t, self.quotes[t], {"A": p}, last, cash, LOW, ("A",))
            return choice.key if choice else None

        for t, boundary in ((1080, D(".8791")), (4080, D(".96182324"))):
            self.assertIsNone(choose(t, boundary))
            self.assertEqual(choose(t, boundary - D("1e-12")), NO)
        self.assertEqual(choose(4080, D(".8791")), NO)
        tally = r.visible(self.valid, 4080)
        self.assertEqual(choose(4080, r.forecast(tally)["A"]), NO)
        self.assertIsNone(choose(4080, r.forecast(tally, margin_floor=.005)["A"]))

    def test_pre_count_rows_explain_the_positive_fit_without_a0(self):
        self.assertEqual(self.cut, 2340)
        full, pre, post = (g for _, g in s.windows(self.valid, self.quotes))
        for key in r.MARKETS:
            self.assertEqual(pre[key] + post[key], full[key])
        self.assertEqual(list(map(len, post.values())), [75, 74, 29, 4, 69, 73, 64])
        for group, expected in zip((full, pre, post), (.163647, .521622, -.100038)):
            self.assertAlmostEqual(a.omit_one(group)["A0"].unconstrained, expected, places=6)

    def test_zero_post_count_fit_and_explicit_missing_contract(self):
        for lag, floor, policy in product(a.LAGS, s.FLOORS, ("R", "V")):
            stream = self.streams[policy]
            post = a.paired(stream, self.quotes, lag, start=s.first_count(stream, lag),
                            margin_floor=floor)
            seen = {k: v for k, v in post.items() if v}
            self.assertEqual(sum(map(len, seen.values())), {30: 388, 90: 381, 300: 360}[lag])
            self.assertEqual(set(post) - set(seen), {"A10"} if lag == 300 else set())
            for k, v in seen.items():
                self.assertLess(a.score({k: v}).unconstrained, 0)
            for equal in (True, False):
                self.assertEqual(a.score(seen, equal_contracts=equal).weight, 0)

    def test_scoring_retains_skips_and_requires_yes_quotes(self):
        groups = a.paired(self.valid, self.quotes)
        rows = [x for values in groups.values() for x in values]
        self.assertEqual(len(rows), 645)
        fallback = sum((k, "NO") in quotes and (k, "YES") not in quotes
                       for quotes in self.quotes.values() for k in r.MARKETS)
        self.assertEqual(fallback, 41)
        fit = a.score(groups)
        for weight in s.WEIGHTS:
            direct = fmean(((1-weight)*m + weight*q - y)**2 for q, m, y in rows)
            self.assertAlmostEqual(s.brier(fit, weight), direct, places=14)
        self.assertLess(s.brier(fit, .5), fit.model)
        self.assertEqual(self.portfolio(0), [])

    def test_better_score_keeps_the_same_losing_position(self):
        half, pure = self.portfolio(.5), self.portfolio(1)
        self.assertEqual(pure, r.replay(self.valid, self.quotes, self.depth, LOW))
        self.assertEqual(a.held(half), 0)
        self.assertEqual(a.held(pure), D("5.125"))
        self.assertEqual([(x.second, x.intent.key) for x in pure if x.unknown],
                         [(1620, ("A10", "YES"))])
        self.assertLess(s.net(half), s.net(pure) - a.held(pure))
        self.assertEqual(s.net(pure) - s.net(half), D("52.0656375737"))
        with self.assertRaises(ValueError):
            a.exposure(pure, half)
        bad = [x for x in pure if x.intent.key == ("A0", "NO")]
        self.assertEqual(bad, [x for x in half if x.intent.key == ("A0", "NO")])
        self.assertEqual((len(bad), sum(x.filled for x in bad)), (12, D("508.20")))
        self.assertEqual(s.net(bad), D("-104.6243290438"))
        keys = (YES, ("Bmargin", "NO"))
        gained = [x for x in pure if x.intent.key in keys]
        self.assertEqual([sum(x.intent.key == key for x in gained) for key in keys], [2, 2])
        self.assertTrue(all(x.second < self.cut for x in gained))
        self.assertEqual(s.net(gained), D("37.8642447"))
        self.assertFalse(any(x.intent.key in keys for x in half))

    def test_switch_preserves_earlier_orders_and_fee_changes_the_sign(self):
        for fee, delta in ((LOW, D("-.2928131")), (HIGH, D(".8417796"))):
            self.assertEqual(self.portfolio(.5, fee),
                             self.portfolio(.5, fee, switch=(self.cut, 1)))
            pure = self.portfolio(1, fee)
            switch = self.portfolio(1, fee, switch=(self.cut, .5))
            self.assertEqual([x for x in pure if x.second < self.cut],
                             [x for x in switch if x.second < self.cut])
            self.assertEqual(a.held(switch), a.held(pure))
            self.assertEqual(s.net(switch) - s.net(pure), delta)

    def test_empty_start_agreement_depends_on_delay(self):
        half, pure = (self.portfolio(w, start=self.cut) for w in (.5, 1))
        self.assertEqual(half, pure)
        self.assertEqual((len(pure), s.net(pure)), (30, D("-29.5785348849")))
        self.assertEqual(a.held(pure), 0)
        start = s.first_count(self.valid, 90)
        self.assertEqual(start, 2400)
        self.assertNotEqual(self.portfolio(.5, start=start, lag=90),
                            self.portfolio(1, start=start, lag=90))

    def test_all_four_tables_match_the_replay(self):
        doc = Path(__file__).resolve().parents[1] / "docs" / "runoff-sensitivity.md"
        output = io.StringIO()
        with redirect_stdout(output):
            s.report()
        printed = [line for line in output.getvalue().splitlines() if line.startswith("| ")]
        tables = [block.splitlines() for block in doc.read_text(encoding="utf-8").split("\n\n")
                  if block.startswith("| ")]
        self.assertEqual(len(tables), 4)
        rows = [line.replace("−", "-") for table in tables for line in table[2:]]
        self.assertEqual(len(rows), 15)
        self.assertEqual(rows, printed)
