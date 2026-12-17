import unittest
from collections import Counter

from research import thin_bids as study, rebuild_thin_bids as raw

U = raw.UNIT


def trade(t, i, buy, incoming, q, u, y=1):
    return (1, y, t, 3, i, buy, incoming, q, u)


class MatchTests(unittest.TestCase):
    def test_one_summary_combines_buy_yes_and_sell_no(self):
        # Passive BUY YES for 40c and SELL NO for 63c. The incoming SELL YES receives 77c.
        tape = raw.groups([
            trade(910, 0, True, False, U, 400000),
            trade(910, 1, False, False, U, 630000, y=0),
            trade(910, 2, False, True, 2*U, 770000),
        ])
        self.assertEqual(raw.volumes(tape[1, 900, 1], 400000), (U, U, True))
        self.assertEqual(len(tape), 1)

    def test_incoming_buy_is_complemented_and_end_is_exclusive(self):
        tape = raw.groups([leg for i, t in enumerate([909, 910, 959, 960]) for leg in (
            trade(t, i*2, True, False, U, 400000, y=0),
            trade(t, i*2+1, True, True, U, 600000),
        )])
        self.assertEqual(raw.volumes(tape[1, 900, 0], 400000), (2*U, 0, False))

    def test_unbalanced_or_missing_summary(self):
        leg = trade(910, 0, True, False, U, 400000)
        for records in ([leg], [leg, leg], [leg, trade(910, 1, False, True, U, 400002)],
                        [leg, trade(911, 1, False, True, U, 400000)]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                raw.groups(records)

    def test_first_match_is_fixed_before_the_full_share_threshold(self):
        small = (U//2, 200000)
        low = (U, 390000)
        self.assertEqual(raw.volumes([[small], [small, low]], 400000), (U, U, False))
        self.assertEqual(raw.volumes([[small, low], [small]], 400000), (U, U, True))
        self.assertEqual(raw.volumes([[small, low]], 400000), (U//2, U, False))
        self.assertEqual(raw.volumes([[low], [small, small]], 400000), (U, U, False))

    def test_rounding_per_leg(self):
        self.assertEqual(raw.volumes([[(U, 399999), (U, 400001), (U, 399998)]], 400000),
                         (2*U, U, True))


class CensusTests(unittest.TestCase):
    def test_bad_deeper_levels_invalidate_the_snapshot(self):
        for bids in ("[[0.4,1],[0.3,1.0000001]]", "[[0.4,1],[0.5,1]]", "[[0.4,1]]"):
            self.assertIsNone(raw.quote(bids, "[[0.6,2]]", 2, 1, .4, .6, .5, .2))

    def test_no_carry_forward_or_one_sided_marks(self):
        book = {(1, 900, 1): (400000, 610000, U, 2*U)}
        self.assertIsNone(raw.pair(book, 1, 900))
        book[1, 900, 0] = (390000, 600000, 3*U, U)
        self.assertIsNone(raw.pair(book, 1, 900))
        book[1, 900, 0] = (390000, 600000, 2*U, U)
        book[1, 960, 1] = book[1, 900, 1]
        panel = dict(raw.cases({1: 1}, book, {(1, 900, 1): [[(U, 400000)]]}))
        self.assertEqual(len(panel), 2)
        self.assertEqual(panel[1, 900, 1][2:4], (None, None))
        row = raw.census("day", {1: 1, 2: 2}, panel)["day", 1]
        self.assertEqual((row["thin_at"], row["thin_known"]), (1, 0))

    def test_ties_have_no_winner_and_missing_is_not_a_zero(self):
        leg = (U, 400000, None, 390000, U, U, True)
        row = raw.census("day", {1: 1}, {(1, 900, i): leg for i in (0, 1)})["day", 1]
        self.assertEqual(row, Counter(contracts=1, paired=1, tied=1))
        self.assertEqual(study.gaps([row]), [])

    def test_incompatible_denominators(self):
        r = Counter(contracts=1, paired=2, thin_at=2, thick_at=1)
        self.assertFalse(study.valid(r))
        r["both"] = 1
        self.assertTrue(study.valid(r))
        r["thin_known"] = 2
        self.assertFalse(study.valid(r))

    def test_published_counts(self):
        data = study.read()
        r = study.pooled(data.values())
        self.assertEqual((len(data), len(study.gaps(data.values()))), (160, 36))
        self.assertEqual((r["paired"]-r["tied"], r["both"]), (7398, 23))
        self.assertEqual((r["thin_lower"], r["thin_at"], r["thick_lower"], r["thick_at"]),
                         (57, 178, 36, 195))
        self.assertEqual((r["with_down5"], r["with_seen5"], r["with_down15"], r["with_seen15"]),
                         (56, 80, 29, 78))
