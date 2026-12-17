"""Whose price recovered? Offline analysis of Polymarket election trades."""

import argparse
import csv
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean
from typing import NamedTuple

DATA = Path(__file__).with_name("data")
CONTRACTS = {"2026-08-04": 170, "2026-08-11": 105, "2026-08-18": 143,
             "2026-09-08": 37, "2026-11-03": 1056}
SLOTS = range(900, 17100, 300)


class Decision(NamedTuple):
    day: str
    race: int
    market: int
    start: int
    yes: int
    slow_q: int
    slow_u: int
    fast_q: int
    fast_u: int
    buy_q: int
    buy_u: int
    sell_q: int
    sell_u: int
    sell_at_line_or_higher_q: int

    @property
    def line(self):
        return (Fraction(self.slow_u, self.slow_q) + Fraction(self.fast_u, self.fast_q)) / 2


class History(NamedTuple):
    market: int
    start: int
    slow_buy_q: int
    slow_buy_u: int
    fast_buy_q: int
    fast_buy_u: int


class Second(NamedTuple):
    market: int
    time: int
    buy_q: int
    buy_u: int
    sell_q: int
    sell_u: int


def prices(row):
    return Fraction(row.buy_u, row.buy_q), Fraction(row.sell_u, row.sell_q)


def read(path, record):
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        if tuple(next(rows, [])) != record._fields:
            raise ValueError("Unexpected CSV schema")
        for cells in rows:
            if len(cells) != len(record._fields):
                raise ValueError("Wrong column count")
            yield record(*(text if name == "day" else int(text)
                           for name, text in zip(record._fields, cells)))


def valid(q, u):
    return 0 < u < q or q == u == 0


def load(folder=DATA):
    windows = {}
    labels = {}
    for x in read(folder / "moves.csv", Decision):
        key = (x.market, x.start)
        if not (x.day in CONTRACTS and 0 < x.race <= CONTRACTS[x.day]
                and 0 < x.market <= sum(CONTRACTS.values()) and x.yes in (0, 1)
                and x.start in SLOTS and key not in windows
                and labels.setdefault(x.market, (x.day, x.race)) == (x.day, x.race)
                and 0 < x.slow_u < x.slow_q and 0 < x.fast_u < x.fast_q
                and Fraction(x.slow_u, x.slow_q) - Fraction(x.fast_u, x.fast_q) >= Fraction(1, 50)
                and valid(x.buy_q, x.buy_u) and valid(x.sell_q, x.sell_u)
                and 0 <= x.sell_at_line_or_higher_q <= x.sell_q):
            raise ValueError("Invalid or duplicate decision")
        if x.sell_q:
            # A weighted mean on or above the line requires at least one qualifying leg.
            filled = x.sell_at_line_or_higher_q
            if (filled == 0 and Fraction(x.sell_u, x.sell_q) >= x.line
                    or filled * x.line > x.sell_u):
                raise ValueError("Impossible sale volume at the recovery threshold")
        windows[key] = x
    paired = defaultdict(list)
    seen = set()
    for s in read(folder / "paired_seconds.csv", Second):
        key = (s.market, s.time // 300 * 300)
        if not (key in windows and s[:2] not in seen and 0 < s.buy_u < s.buy_q and 0 < s.sell_u < s.sell_q):
            raise ValueError("Unmatched, invalid or duplicate second")
        paired[key].append(s)
        seen.add(s[:2])
    for key, seconds in paired.items():
        x = windows[key]
        for side in ("buy", "sell"):
            q = getattr(x, side + "_q") - sum(getattr(s, side + "_q") for s in seconds)
            u = getattr(x, side + "_u") - sum(getattr(s, side + "_u") for s in seconds)
            if not valid(q, u):
                raise ValueError("Shared seconds cannot reconcile to the five-minute totals")
    if {x.day for x in windows.values()} != set(CONTRACTS):
        raise ValueError("Missing election day")
    return [(x, paired[key]) for key, x in windows.items()]


def classify(window, shared=()):
    """Two marks using the same threshold. With shared seconds, give each second equal weight."""
    if shared:
        buy, sell = map(mean, zip(*(prices(s) for s in shared)))
    else:
        buy, sell = prices(window)
    return int(buy >= window.line), int(sell >= window.line)


def report(rows):
    counts = Counter()
    gaps = defaultdict(list)
    for x, shared in rows:
        counts["moves"] += 1
        if not (x.buy_q and x.sell_q):
            name = "buy_only" if x.buy_q else "sell_only" if x.sell_q else "silent"
            counts[name] += 1
            continue
        counts["two_sides"] += 1
        b, s = classify(x)
        all_price = Fraction(x.buy_u + x.sell_u, x.buy_q + x.sell_q)
        counts["buy"] += b
        counts["sell"] += s
        counts["pooled"] += all_price >= x.line
        counts["buy_above_only"] += b > s
        counts["sell_above_only"] += s > b
        counts["mean_not_sale"] += all_price >= x.line and not s
        counts["no_sale"] += all_price >= x.line and x.sell_at_line_or_higher_q == 0
        if shared:
            paired_b, paired_s = classify(x, shared)
            counts["matched"] += 1
            counts["raw_buy"] += b
            counts["raw_sell"] += s
            counts["paired_buy"] += paired_b
            counts["paired_sell"] += paired_s
            gaps[x.day, x.race].append(paired_b - paired_s)
    counts["events"] = len(gaps)
    counts["event_gap"] = mean(mean(v) for v in gaps.values()) if gaps else None
    return counts


def with_history(rows, folder=DATA):
    """A one-to-one join. The other side is the residual from the observed total."""
    lookup = {}
    for h in read(folder / "past_sides.csv", History):
        if h[:2] in lookup:
            raise ValueError("Duplicate history")
        lookup[h[:2]] = h
    found = []
    for x, shared in rows:
        h = lookup.pop((x.market, x.start), None)
        if h is None:
            raise ValueError("Missing history")
        for q, u, buy_q, buy_u in ((x.slow_q, x.slow_u, h.slow_buy_q, h.slow_buy_u),
                                   (x.fast_q, x.fast_u, h.fast_buy_q, h.fast_buy_u)):
            if not (valid(buy_q, buy_u) and valid(q - buy_q, u - buy_u)):
                raise ValueError("Past trade totals do not balance")
        found.append((x, h, bool(shared)))
    if lookup:
        raise ValueError("Unmatched history")
    return found


def blend(buy_share, buy, sell):
    return buy_share * buy + (1 - buy_share) * sell


def mix_group(x, h):
    """Classify the past before checking either side of the follow-up."""
    if h.fast_buy_q in (0, x.fast_q):
        return None
    purchases = Fraction(h.fast_buy_u, h.fast_buy_q)
    sales = Fraction(x.fast_u - h.fast_buy_u, x.fast_q - h.fast_buy_q)
    if max(purchases, sales) < x.line:
        return "below"
    if blend(Fraction(h.slow_buy_q, x.slow_q), purchases, sales) >= x.line:
        return "old"
    return "one"


def weight_test(x, h):
    group = mix_group(x, h)
    return None if group is None else group == "old"


def follow_up(x, h, buy, sell):
    mixed = Fraction(x.buy_u + x.sell_u, x.buy_q + x.sell_q)
    fixed = blend(Fraction(h.fast_buy_q, x.fast_q), buy, sell)
    return mixed, fixed


def mix_counts(rows, minimum=0):
    """Hold the fast buy share constant when grading the next five minutes."""
    out = Counter()
    for x, h, shared in rows:
        tag = weight_test(x, h)
        if tag is None:
            out["missing_fast_side"] += 1
            continue
        if min(h.fast_buy_q, x.fast_q - h.fast_buy_q) < minimum:
            continue
        group = "can" if tag else "cannot"
        out[group, "before"] += 1
        if not (x.buy_q and x.sell_q):
            continue
        out["paired"] += 1
        out["shared"] += shared
        buy, sell = prices(x)
        mixed, fixed = follow_up(x, h, buy, sell)
        above, still = mixed >= x.line, fixed >= x.line
        out[group, "paired"] += 1
        out[group, "mixed"] += above
        out[group, "fixed"] += still
        out["mixed"] += above
        out["fixed"] += still
        out["lost"] += above and not still
        out["added"] += still and not above
        if (above and buy < Fraction(h.fast_buy_u, h.fast_buy_q)
                and sell < Fraction(x.fast_u - h.fast_buy_u, x.fast_q - h.fast_buy_q)):
            out["both_down"] += 1
    return out


def controls(rows):
    """Split the old comparison group and average within shared dates or events."""
    totals = Counter()
    dates, events = defaultdict(Counter), defaultdict(Counter)
    for x, h, _ in rows:
        g = mix_group(x, h)
        if g is None:
            continue
        totals[g, "before"] += 1
        if not (x.buy_q and x.sell_q):
            continue
        buy, sell = prices(x)
        mixed, fixed = follow_up(x, h, buy, sell)
        for counts in (totals, dates[x.day], events[x.day, x.race]):
            counts[g, "paired"] += 1
            counts[g, "mixed"] += mixed >= x.line
            counts[g, "fixed"] += fixed >= x.line
            counts[g, "sell"] += sell >= x.line

    def gaps(groups):
        def rate(c, g, k):
            return Fraction(c[g, k], c[g, "paired"])

        shared = [c for c in groups.values() if c["old", "paired"] and c["one", "paired"]]
        return [dict(old=c["old", "paired"], one=c["one", "paired"],
                     **{k: rate(c, "old", k) - rate(c, "one", k) for k in ("mixed", "fixed", "sell")})
                for c in shared]

    return totals, gaps(dates), gaps(events)


def show_mix(rows):
    data = with_history(rows)
    r = mix_counts(data)
    print(f"Missing a side in the fast minute: {r['missing_fast_side']}/{len(data)}")
    print(f"Both sides in the fast minute and after: {r['paired']}. "
          f"Mixed {r['mixed']}, fixed {r['fixed']}, lost {r['lost']}, added {r['added']}.")
    print(f"Mixed recovery while both side prices fell: {r['both_down']}")
    paired = defaultdict(set)
    for x, h, _ in data:
        tag = weight_test(x, h)
        if tag is not None and x.buy_q and x.sell_q:
            paired[x.day, x.race].add(tag)
    nov = mix_counts(row for row in data if row[0].day == "2026-11-03")
    print(f"Events with both groups: {sum(len(v) == 2 for v in paired.values())}. "
          f"November paired: {nov['paired']}, including {nov['shared']} with a shared second.")
    print("Min shares per side   Old mix enough   Before   Paired   Mixed   Fixed")
    for size in (0, 10, 50):
        c = mix_counts(data, size * 1_000_000)
        for tag in ("can", "cannot"):
            counts = [c[tag, k] for k in ("before", "paired", "mixed", "fixed")]
            print(f"{size:>19} {tag:>16} " + " ".join(f"{n:>7}" for n in counts))
    by_group, dates, events = controls(data)
    print("Old mix enough / one side high enough / both below")
    print("Group  Before  Paired   Mixed   Fixed    Sell")
    for g in ("old", "one", "below"):
        fields = ("before", "paired", "mixed", "fixed", "sell")
        print(f"{g:5}" + "".join(f"{by_group[g, k]:>8}" for k in fields))
    for unit, pairs in (("dates", dates), ("events", events)):
        if pairs:
            values = [mean(p[k] for p in pairs) for k in ("mixed", "fixed", "sell")]
            a, b = (sum(p[g] for p in pairs) for g in ("old", "one"))
            print(f"Old mix vs one side ({a} vs {b}), {len(pairs)} shared {unit} equally weighted (mixed, fixed, sell): "
                  + ", ".join(f"{100 * float(v):+.2f} pp" for v in values))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mix", action="store_true", help="hold the prior buy share fixed")
    args = parser.parse_args(argv)
    data = load()
    if args.mix:
        show_mix(data)
        return
    print("Election    Slots Moves Both   Buy Mixed Sell   Common  Whole B/S  Matched B/S")
    for day, n in CONTRACTS.items():
        a = report([pair for pair in data if pair[0].day == day])
        print(f"{day} {n * len(SLOTS):6} {a['moves']:5} {a['two_sides']:4}"
              f" {a['buy']:5} {a['pooled']:5} {a['sell']:4} {a['matched']:8}"
              f" {a['raw_buy']:6}/{a['raw_sell']:<4} {a['paired_buy']:6}/{a['paired_sell']:<4}")
        print(f"  Mixed recovered but sell average did not: {a['mean_not_sale']}."
              f" No sale leg reached the line in {a['no_sale']}.")
        if a["events"]:
            print(f"  Matched buy minus sell, equal weight per event ({a['events']}): {100 * a['event_gap']:+.2f} pp")


if __name__ == "__main__":
    main()
