"""Regression checks for the information-to-execution case study."""
import io
import unittest
from contextlib import redirect_stdout
from decimal import Decimal as D
from pathlib import Path

from research import runoff as r
from research import runoff_attribution as a


class TimingAndWeights(unittest.TestCase):
    def test_invalid_edit_does_not_admit_a_future_correction(self):
        first = r.Report(7, 100, 2, 1000)
        last = r.Report(19, 120, 4, 1400)
        news = a.streams([r.Report(1, 0, 0, 0), first, r.Report(13, 0, 0, 0), last])
        for lag in a.LAGS:
            with self.subTest(lag=lag):
                self.assertIsNone(r.visible(news["V"], lag + 7, lag))
                self.assertIs(r.visible(news["R"], lag + 13, lag), first)
                self.assertEqual(r.visible(news["R"], lag + 19, lag).votes, 0)
                self.assertIs(r.visible(news["V"], lag + 19, lag), first)
                self.assertIs(r.visible(news["V"], lag + 20, lag), last)
                self.assertIsNone(r.visible(news["F"], lag + 20, lag))

    def test_blend_clips_after_pooling_and_handles_no_disagreement(self):
        # Three observations of one contract and one of the other.
        groups = {"x": [(.8, .3, 1)] * 3, "y": [(.8, .3, 0)]}
        self.assertAlmostEqual(a.score(groups).weight, .9)
        self.assertAlmostEqual(a.score(groups, equal_contracts=True).weight, .4)
        self.assertAlmostEqual(a.score(groups).gain, .2025)
        self.assertEqual(a.score({"x": groups["x"]}).weight, 1)
        self.assertEqual(a.score({"y": groups["y"]}).weight, 0)
        self.assertIsNone(a.score({"x": [(.5, .5, 1)]}).weight)
        with self.assertRaises(ValueError):
            a.score({"x": []})

    def test_unknown_order_cannot_cancel_a_known_miss(self):
        pick = r.Intent(("A10", "YES"), 1000, D("5.125"))
        missing = r.arrive(1620, pick, None, D(".01"))
        miss = r.arrive(1620, pick, r.levels("1100:1000000"), D(".01"))
        self.assertEqual(a.held([missing, miss]), pick.reserve)
        with self.assertRaises(ValueError):
            a.exposure([missing], [miss])
        later = r.arrive(1680, pick, None, D(".01"))
        with self.assertRaises(ValueError):
            a.exposure([missing], [later])


class CaseStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policies = a.streams(r.reports())
        cls.q, cls.depth = r.books()

    def paths(self, rate, lag=30, markets=r.MARKETS):
        return {p: r.replay(news, self.q, self.depth, rate, markets, lag=lag)
                for p, news in self.policies.items()}

    def test_all_seven_and_each_omission(self):
        for p, row, contract in (("R", .1578032952, .0664004330),
                                 ("V", .1636470126, .0689316923)):
            groups = a.paired(self.policies[p], self.q)
            self.assertEqual([len(g) for g in groups.values()], [115, 115, 61, 42, 101, 110, 101])
            for equal, value in ((False, row), (True, contract)):
                self.assertEqual(a.score(groups, equal_contracts=equal).weight, 0)
                fits = a.omit_one(groups, equal_contracts=equal)
                fit = fits.pop("A0")
                self.assertAlmostEqual(fit.weight, value, places=9)
                self.assertLess(0, fit.gain)
                self.assertLess(fit.gain, .00037)
                self.assertEqual([s.weight for s in fits.values()], [0] * 6)
            if p == "V":
                single = a.score({"A5": groups["A5"]})
                self.assertAlmostEqual(single.model, .03682858)
                self.assertAlmostEqual(single.mid, .05107523)

    def test_lag_changes_the_score_without_changing_the_path(self):
        losses = [a.score(a.paired(self.policies["V"], self.q, lag)).model for lag in a.LAGS]
        self.assertLess(losses[0], losses[1])
        for rate in a.RATES:
            base = self.paths(rate)
            self.assertEqual(base["V"], self.paths(rate, 90)["V"])
            self.assertNotEqual(base["R"], self.paths(rate, 90)["R"])
            self.assertNotEqual(base["V"], self.paths(rate, 300)["V"])
            for lag in a.LAGS:
                one = self.paths(rate, lag, ("A",))
                self.assertEqual(one["R"], one["F"])
                self.assertEqual(one["V"], one["F"])
                self.assertEqual(a.held(one["V"]), 0)
                for path in self.paths(rate, lag).values():
                    self.assertLess(r.settlement(path, "A0"), 0)
                    self.assertEqual([(x.second, x.intent.key, x.intent.limit)
                                      for x in path if x.unknown], [(1620, ("A10", "YES"), 1000)])
                    self.assertEqual(a.held(path), 50 * (D(".10") + rate / 4))
                    self.assertGreater(1000 - a.spent(path) - a.held(path), 460)

    def test_two_policy_changes_and_local_vs_global_exceptions(self):
        news = self.policies["V"]
        self.assertEqual([t for t in r.TIMES if r.forecast(r.visible(news, t))
                          != r.forecast(r.visible(self.policies["R"], t))], [4740, 4980])
        token = ("Bmargin", "YES")
        self.assertEqual(self.q[5040][token].snapshot_ms, 4837188)
        for rate in a.RATES:
            paths = self.paths(rate)
            reset, valid = [{x.second: x.intent for x in paths[p]} for p in ("R", "V")]
            self.assertEqual([t for t in r.TIMES if reset.get(t) != valid.get(t)], [4980, 5040])
            self.assertNotIn(4740, valid)
            self.assertEqual(reset[4980].key, ("A5", "YES"))
            self.assertEqual(valid[4980].key, token)
            self.assertEqual(reset[5040], valid[4980])
            self.assertNotIn(5040, valid)
            for t in r.TIMES:
                self.assertEqual(a.fork(t, paths["V"], news, self.q, rate), valid.get(t))
            for gap in (False, True):
                for snap in (False, True):
                    def pick(key):
                        return a.action(a.fork(5040, paths["V"], news, self.q, rate, token=key,
                                               waive_gap=gap, waive_snapshot=snap))

                    self.assertEqual(pick(token), "Bmargin YES" if gap and snap else "skip")
                    self.assertEqual(pick(None), "A NO" if gap else "skip")

    def test_savings_by_token_include_timing_and_price_changes(self):
        for rate, five, fifteen in ((D(".01"), D("4.11130375"), D("1.66621150")),
                                    (D(".04"), D("4.233715"), D("1.714846"))):
            paths = self.paths(rate)
            for key in r.TOKENS:
                outlay = {p: a.spent([x for x in path if x.intent.key == key])
                          for p, path in paths.items()}
                savings = {("A5", "YES"): five, ("A15", "YES"): fifteen}
                self.assertEqual(outlay["F"] - outlay["V"], savings.get(key, 0))
                if key != ("A5", "YES"):
                    self.assertEqual(outlay["R"], outlay["V"])

    def test_exposure_reconstructs_all_payoffs_and_sign_reversal(self):
        for rate, savings, extra in ((D(".01"), D("5.77751525"), D(".9593195")),
                                     (D(".04"), D("5.948561"), D(".987278"))):
            paths = self.paths(rate)
            v, f, reset = (paths[k] for k in ("V", "F", "R"))
            expected = {("A5", "YES"): D("-189.47"), ("A15", "YES"): D(-100)}
            self.assertEqual(a.exposure(v, f), (savings, expected))
            self.assertEqual(a.exposure(reset, v), (-extra, {("A5", "YES"): D(50)}))
            self.assertGreater(savings - a.held(v), 0)
            if rate == D(".01"):
                self.assertEqual(r.settlement(v, "A0") - a.held(v), D("-53.0221597163"))
            differences = {}
            for state in r.MARKETS[2:]:
                differences[state] = r.settlement(v, state) - r.settlement(f, state)
                self.assertEqual(differences[state], savings + expected.get((state, "YES"), 0))
                self.assertEqual(r.settlement(reset, state) - r.settlement(v, state),
                                 (50 if state == "A5" else 0) - extra)
            # Both hypothetical distributions keep P(A)=.8 and P(A0)=.6.
            common = D(".6") * differences["A0"] + D(".2") * differences["Bmargin"]
            self.assertGreater(common + D(".2") * differences["A10"], 0)
            self.assertLess(common + D(".2") * differences["A5"], 0)

    def test_report_tables_recomputed(self):
        doc = Path(__file__).resolve().parents[1] / "docs" / "information-value.md"
        rows = [line.replace("−", "-") for line in doc.read_text(encoding="utf-8").splitlines()
                if line.startswith("| ") and not line.startswith(("| ---", "| Weighting",
                                                                 "| Exception", "| News lag"))]
        self.assertEqual(len(rows), 13)
        output = io.StringIO()
        with redirect_stdout(output):
            a.report()
        for row in rows:
            self.assertIn(row, output.getvalue().splitlines())
