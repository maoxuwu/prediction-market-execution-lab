"""Rebuild the Swiss vote comparisons using only the released daily counts."""

from dataclasses import replace
from datetime import date
from fractions import Fraction as F
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from research import rebuild_swiss as source
from research import swiss


def example(**changes):
    row = dict(zip(source.FIELDS, (
        "1", "10.02.2010", "1", "9999", "02.02.2010", "1", "1", "1",
        "2", "1", "2", "1", "1", "1", "1",
    )))
    return {**row, **changes}


class VoteDefinition(unittest.TestCase):
    def test_chambers_have_equal_weight(self):
        # Pooling the two chambers gives 143/228 and assigns the middle band.
        r = example(nrja="115", nrnein="75", srja="28", srnein="10")
        self.assertEqual(source.signal(r), ("yes", "high"))
        self.assertEqual(source.signal(example()), ("yes", "middle"))  # exactly 2/3
        r = example(nrja="1", nrnein="2", srja="1", srnein="2",
                    **{"bv-pos": "2", "nr-pos": "2", "sr-pos": "2"})
        self.assertEqual(source.signal(r), ("no", "middle"))  # exactly 1/3

    def test_missing_late_and_inconsistent(self):
        for field, value in (("nrnein", "."), ("srja", "1"), ("sr-pos", "2"),
                             ("dat-parl", "03.02.2010"), ("dat-parl", ".")):
            self.assertEqual(source.signal(example(**{field: value})), ("none", "-"))

    def test_legal_passage(self):
        self.assertEqual(source.outcome(example(stand="0", annahme="0")), (0, 1))
        self.assertEqual(source.outcome(example(rechtsform="2", stand="3")), (1, 0))
        with self.assertRaises(ValueError):
            source.outcome(example(stand="0"))
        with self.assertRaises(ValueError):
            source.outcome(example(rechtsform="2", stand="1"))

    def test_entire_date_excluded(self):
        for kind in ("4", "5"):
            rows = [example(), example(anr="2", rechtsform=kind)]
            self.assertEqual(list(source.collapse(rows)), [])
        with self.assertRaises(ValueError):
            list(source.collapse([example(), example()]))


class Scoring(unittest.TestCase):
    def test_one_date_is_one_observation_per_group(self):
        a = swiss.Cell(date(2009, 5, 1), "mandatory", "yes", "high", 3, 3, 0)
        b = replace(a, support="middle", proposals=1, adopted=0)
        c = replace(b, day=date(2009, 6, 1))
        data = [a, b, c]
        self.assertEqual(swiss.counts(data, 2, True)[("mandatory", "yes")], [F(3, 4), 2])
        self.assertEqual(swiss.counts(data, 2, False)[("mandatory", "yes")], [3, 5])
        self.assertEqual(swiss.brier_sum(F(1, 2), 4, 2), 1)

    def test_same_day_outcomes_and_future_dates_stay_out(self):
        d = date(2010, 3, 7)
        base = swiss.Cell(date(2009, 2, 8), "initiative", "no", "low", 1, 1, 0)
        today = replace(base, day=d, proposals=2, adopted=1)
        late = replace(base, day=date(2010, 2, 28), adopted=0)
        future = replace(base, day=date(2010, 4, 10), adopted=0)
        alone = swiss.replay([base, today])[d]
        self.assertEqual(alone, swiss.replay([future, today, late, base])[d])
        self.assertEqual(alone["form"], F(5, 18))
        # Score two opposite outcomes at the same probability.
        self.assertEqual(alone["advice"], (F(19, 27)**2 + F(8, 27)**2) / 2)

    def test_empty_child_and_missing_advice(self):
        history = [{("optional",): (F(3), 5)}, {("optional", "yes"): (F(2), 3)}, {}]
        pred = swiss.forecast(("optional", "yes", "middle"), history)
        self.assertEqual(pred["advice"], pred["band"])
        self.assertEqual(pred["matched"], pred["band"])
        missing = swiss.forecast(("optional", "none", "-"), history)
        self.assertEqual(set(missing.values()), {F(4, 7)})

    def test_no_extra_information_can_still_change_the_score(self):
        # The lone group always passes. No split adds information.
        prior = [(F(1), 1)] * 3
        history = [{("optional", "yes", "high")[:i]: v} for i, v in enumerate(prior, 1)]
        p = swiss.forecast(("optional", "yes", "high"), history)
        self.assertEqual([p[k] for k in ("form", "advice", "band")], [F(2, 3), F(19, 27), F(179, 243)])
        self.assertTrue(p["band"] == p["repeat"] == p["matched"] > p["advice"] > p["form"])


class PublishedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = swiss.load()
        cls.scores = swiss.replay(cls.panel)
        cls.drop = swiss.omit(cls.scores)

    def test_denominators(self):
        self.assertEqual(len(self.panel), 213)
        self.assertEqual(len({c.day for c in self.panel}), 115)
        test = [c for c in self.panel if c.day.year >= 2010]
        self.assertEqual(sum(c.proposals for c in self.panel), 319)
        self.assertEqual(sum(c.proposals for c in test), 111)
        self.assertEqual(sum(c.proposals for c in test if c.advice == "none"), 2)
        self.assertEqual(sum(c.popular_only for c in test), 2)
        self.assertEqual(len(self.scores), 42)

    def test_controls_and_sensitivities(self):
        losses = [round(float(swiss.mean(self.scores, m)), 9) for m in swiss.MODELS]
        self.assertEqual(losses, [.126174380, .124330706, .124185957, .124179113, .124259467])
        for options, gap in [
            ({"weight": 4}, .000745348), ({"weight": 16}, -.000470650),
            ({"lag": 90}, .000404199), ({"by_day": False}, .000403415),
            ({"popular": True}, -.001192195),
        ]:
            actual = swiss.difference(swiss.replay(self.panel, **options))
            self.assertEqual(round(float(actual), 9), gap)

    def test_deletions(self):
        self.assertEqual(sum(v > 0 for v in self.drop.values()), 10)
        self.assertEqual(max(self.drop, key=self.drop.get), date(2022, 2, 13))
        self.assertEqual(min(self.drop, key=self.drop.get), date(2024, 3, 3))
        years = swiss.omit(self.scores, years=True)
        self.assertEqual([y for y in years if years[y] > 0], [2015, 2021, 2022, 2024])

    def test_chart_has_each_day_at_its_recomputed_height(self):
        root = ET.parse(Path(__file__).resolve().parents[1] / "docs" / "swiss.svg")
        points = [t for t in root.iter() if t.get("id", "").startswith("day-")]
        self.assertEqual(len(points), len(self.drop))
        for i, (point, (day, loss)) in enumerate(zip(points, self.drop.items())):
            self.assertEqual(point.get("id"), f"day-{day}")
            self.assertEqual(point.get("transform"), f"translate({100+20.5*i} {295-137000*float(loss):.3f})")

    def test_published_tables_and_command(self):
        from contextlib import redirect_stdout
        from io import StringIO

        article = (Path(__file__).resolve().parents[1] / "docs" / "swiss.md").read_text(encoding="utf-8")
        table = [[x.strip() for x in row.strip("|").split("|")]
                 for row in article.splitlines() if row.startswith("|")]
        self.assertEqual(len(table), 11)
        output = StringIO()
        with redirect_stdout(output):
            swiss.report(self.panel, daily=True)
        lines = output.getvalue().splitlines()
        for i, (start, end) in enumerate([(2010, 2017), (2018, 2025), (2010, 2025)]):
            part = {d: row for d, row in self.scores.items() if start <= d.year <= end}
            n = sum(c.proposals for c in self.panel if c.day in part)
            scores = [f"{float(swiss.mean(part, m)):.6f}" for m in ("form", "advice", "band")]
            delta = f"{float(swiss.difference(part)):+.6f}"
            label = "All dates" if i == 2 else f"{start}–{end}"
            self.assertEqual(table[i+2], [label, str(len(part)), str(n), *scores, delta.replace("-", "−")])
            self.assertEqual(lines[i+2].split(), [f"{start}-{end}", str(len(part)), *scores, delta])
        for row, name in zip(table[-4:], ("advice", "repeat", "matched", "band")):
            self.assertEqual(row[-1], f"{float(swiss.mean(self.scores, name)):.6f}")
        for line, (day, row) in zip(lines[-len(self.drop):], self.scores.items()):
            gap = float(row["band"] - row["advice"])
            self.assertEqual(line.split(), [str(day), f"{gap:+.9f}", f"{float(self.drop[day]):+.9f}"])

    def test_worked_examples(self):
        for day, band, expected in [
            (date(2022, 2, 13), "middle", (1, 1, "8.53%", "15.78%")),
            (date(2024, 3, 3), "low", (2, 1, "8.97%", "6.69%")),
        ]:
            history = [c for c in self.panel if (day - c.day).days > 7]
            prior = [swiss.counts(history, level, True) for level in (1, 2, 3)]
            cell, = [c for c in self.panel if c.day == day and c.form == "initiative" and c.support == band]
            p = swiss.forecast((cell.form, cell.advice, cell.support), prior)
            self.assertEqual((cell.proposals, cell.adopted, f"{float(p['advice']):.2%}",
                              f"{float(p['band']):.2%}"), expected)

    def test_zero_differences_can_change_day_weights(self):
        advised = swiss.replay(self.panel, advised_only=True)
        changed = [d for d in self.scores if self.scores[d] != advised[d]]
        self.assertEqual(changed, [date(2012, 6, 17), date(2013, 3, 3)])
        for d in changed:
            gap = self.scores[d]["band"] - self.scores[d]["advice"]
            self.assertEqual(advised[d]["band"] - advised[d]["advice"], F(3, 2) * gap)
        self.assertEqual(round(float(swiss.difference(advised)), 9), .000009441)
        self.assertLess(swiss.difference(self.scores), 0)
