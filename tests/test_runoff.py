import csv
import unittest
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory

from research import runoff as run
from research.rebuild_runoff import states

YES = ("A", "YES")
NO_B = ("B", "NO")
RATE = D(".01")


class InformationTests(unittest.TestCase):
    def test_strict_delay_and_invalid_version(self):
        one = run.Report(10, 100, 6, 5000)
        invalid = run.Report(16, 0, 0, 0)
        news = [one, invalid]
        self.assertIsNone(run.visible(news, 40))
        self.assertIs(run.visible(news, 46), one)
        self.assertEqual(run.forecast(run.visible(news, 47)), run.forecast())
        with self.assertRaises(ValueError):
            run.Report(16, 100, 11, 5000)

    def test_probabilities_and_signed_lead(self):
        positive = run.forecast(run.Report(0, 10**6, 50000, 9900))
        negative = run.forecast(run.Report(0, 10**6, -50000, 9900))
        self.assertLess(negative["A"], run.forecast()["A"])
        self.assertGreater(positive["A"], run.forecast()["A"])
        for values in [positive, negative, run.forecast()]:
            self.assertEqual(values["B"], values["Bmargin"])
            self.assertAlmostEqual(sum(values[k] for k in run.MARKETS[2:]), 1)
            self.assertAlmostEqual(sum(values[k] for k in run.MARKETS[2:-1]), values["A"])

    def test_snapshot_then_removal_and_strict_cutoff(self):
        t = (run.TIMES[0] - 1) * 1000
        image = dict(event_type="book", bids='[["0.2","2"]]',
                     asks='[["0.3","100"],["0.5","2"]]')
        remove = dict(event_type="price_change", side="SELL", price="0.3",
                      size=D(0), best_bid="0.2", best_ask="0.5")
        # Equal-clock removal is too late to change the decision.
        panel = states([(t, remove), (t-1, image)])
        self.assertEqual(next(panel)[-1], "3000:50000000")
        self.assertEqual(next(panel)[-1], "5000:2000000")
        self.assertIsNone(next(states([(t-1, remove)])))  # No snapshot.
        panel = states([(t-2, image), (t-1, dict(remove, best_ask="0.4"))])
        self.assertIsNone(next(panel))  # Inconsistent reported and reconstructed ask.

    def test_bad_ladder_or_incomplete_grid(self):
        for text in ("5000:0", "5000:1 4900:1", "5000:50000001", "10000:1", "10:1 10:1"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                run.levels(text)
        with TemporaryDirectory() as d:
            p = Path(d) / "bad.csv"
            with p.open("w", newline="") as f:
                rows = csv.writer(f)
                rows.writerow(["second", "market", "side", "age_ms", "seed_age_ms", "bid", "ask", "arrival"])
                rows.writerow([-300, "A", "YES", "", "", "", "", ""])
            with self.assertRaises(ValueError):
                run.books(p)


class Orders(unittest.TestCase):
    def test_economic_tie_does_not_depend_on_the_last_float_bit(self):
        q = run.Quote(200, 300, -1001, -2000)
        values = {"A": 0.8562222053552773, "B": 0.14377779464472273}
        pick = run.select(0, {("B", "YES"): q, ("A", "NO"): q}, values, {}, 100, RATE)
        self.assertEqual(pick.key, ("A", "NO"))

    def test_minimum_edge_and_snapshot_after_arrival(self):
        q = run.Quote(4800, 5000, 598999, 1001)
        exact = {"A": .5225}  # 50c + 0.25c fee + 2c hurdle
        self.assertIsNone(run.select(600, {YES: q}, exact, {}, 100, RATE))
        above = {"A": .523}
        self.assertIsNotNone(run.select(600, {YES: q}, above, {YES: 0}, 100, RATE))
        old = run.Quote(4800, 5000, 598999, 1000)
        self.assertIsNone(run.select(600, {YES: old}, above, {YES: 0}, 100, RATE))
        self.assertIsNone(run.select(600, {YES: q}, above, {YES: 1}, 100, RATE))
        future = run.Quote(4800, 5000, 599000, 1001)
        self.assertIsNone(run.select(600, {YES: future}, above, {}, 100, RATE))

    def test_exact_cash_fractional_ladder_and_limit(self):
        q = run.Quote(4800, 4901, -1001, -2000)
        reserve = D("25.125")
        pick = lambda cash: run.select(0, {YES: q}, {"A": .9}, {}, cash, RATE)
        self.assertIsNone(pick(reserve - D(".00001")))
        order = pick(reserve)
        self.assertEqual((order.limit, order.reserve), (5000, reserve))
        a = run.arrive(0, order, run.levels("4000:1250000 5000:2500000 5001:18000000"), RATE)
        self.assertEqual((a.filled, a.cost, a.fee), (D("3.75"), D("1.75"), D(".00925")))
        self.assertEqual(run.settlement([a], "A0"), D("1.99075"))
        self.assertEqual(run.settlement([a], "Bmargin"), D("-1.75925"))
        self.assertFalse(run.arrive(0, order, run.levels("5100:2000000"), RATE).unknown)
        self.assertTrue(run.arrive(0, order, None, RATE).unknown)

    def test_unknown_reservations_cannot_be_reused(self):
        decisions = {}
        for i, t in enumerate(run.TIMES):
            key = run.TOKENS[i % len(run.TOKENS)]
            age = (t-1)*1000 - 1
            decisions[t] = {key: run.Quote(900, 1000, age, age)}
        # Make every token equally attractive and each attempt lock 17.50.
        from unittest.mock import patch
        with patch.object(run, "forecast", return_value=dict.fromkeys(run.MARKETS, .5)):
            missing = dict.fromkeys((t, k) for t in run.TIMES for k in run.TOKENS)
            events = run.replay([], decisions, missing, D(1))
            self.assertEqual(len(events), 57)
            self.assertEqual(sum(e.intent.reserve for e in events), D("997.50"))


class HistoricalPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q, cls.a = run.books()
        cls.n = run.reports()

    def test_frozen_control_actions_and_prefix(self):
        base = run.replay(self.n, self.q, self.a, RATE, ("A",))
        self.assertEqual(base, run.replay([], self.q, self.a, RATE, ("A",)))
        self.assertEqual(len(base), 11)
        self.assertEqual((base[4].second, base[2].filled), (1680, D("2.13")))
        self.assertEqual(run.settlement(base, "A0"), D("6.09621212"))
        self.assertLess(run.settlement(base[:4], "Bmargin"), 0)
        self.assertGreater(run.settlement(base[:5], "Bmargin"), 0)
        self.assertGreater(run.settlement(base[:5], "A0"), 0)
        after_news = run.replay(self.n, self.q, self.a, RATE, ("A",), start=2340)
        self.assertLess(run.settlement(after_news, "A0"), 0)

    def test_shared_cash_and_outcome_exposure(self):
        frozen = run.replay([], self.q, self.a, RATE)
        full = run.replay(self.n, self.q, self.a, RATE)
        self.assertEqual((len(full), len(frozen), len(set(full) & set(frozen))), (61, 65, 58))
        self.assertEqual(sum(a.intent.reserve for a in full if a.unknown), D("5.125"))
        self.assertEqual(run.settlement(full, "A0"), D("-48.8564792163"))
        self.assertGreater(run.settlement(full, "A0"), run.settlement(frozen, "A0"))
        self.assertLess(run.settlement(full, "A5"), run.settlement(frozen, "A5"))
        self.assertEqual(run.brier(self.n, self.q)[0], 645)
        self.assertEqual(run.brier(self.n, self.q, ("A",))[0], 115)
        self.assertAlmostEqual(run.brier(self.n, self.q)[1][1], .072436648, places=8)
        self.assertAlmostEqual(run.brier(self.n, self.q)[1][2], .033799906, places=8)
        changed = run.replay(self.n, self.q, self.a, D(".04"))
        self.assertEqual(run.settlement(changed, "A0"), D("-63.0325868652"))

    def test_one_minute_shadow_switch_is_an_invalidation(self):
        for rate in (RATE, D(".04")):
            with self.subTest(rate=rate):
                trace = list(run.compare_minutes(self.n, self.q, self.a, rate))
                self.assertEqual(len(trace), 120)
                changes = [row for row in trace if row[1]]
                self.assertEqual(len(changes), 22)
                switches = [r for r in trace if r[2] != r[3]]
                self.assertEqual(len(switches), 1)
                t, changed, current, previous, trade = switches[0]
                self.assertEqual((t, changed, trade.intent), (4980, True, current))
                self.assertEqual(current.key, ("A5", "YES"))
                self.assertEqual(previous.key, ("Bmargin", "YES"))
                self.assertGreater(run.visible(self.n, t - 60).votes, 0)
                self.assertEqual(run.visible(self.n, t).votes, 0)
                self.assertGreater(run.visible(self.n, t + 60).votes, 0)

    def test_unknown_arrival_excluded_from_known_net(self):
        missing = self.a.copy()
        missing[run.TIMES[0], YES] = None
        r = run.replay(self.n, self.q, missing, RATE, ("A",))
        self.assertTrue(r[0].unknown)
        self.assertEqual((r[0].filled, r[0].cost, r[0].fee), (0, 0, 0))
        self.assertEqual(run.settlement(r[:1], "A0"), 0)
        with self.assertRaises(ValueError):
            run.brier(self.n, self.q, state="other")
