"""Which quiet questions get a place on a limited watchlist? See docs/watchlist.md."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from fractions import Fraction

from .quiet import CHECKS, panel

CAPACITIES = (1, 5, 10, 20, 50)


def candidates(series, cutoff):
    """Only slots strictly before cutoff affect eligibility and rank. Units are 5s."""
    races = sorted({race for race, _, _ in series})
    if len(races) < 2 or cutoff < 10:
        raise ValueError("Need two races and a complete quiet window")
    following = dict(zip(races, races[1:] + races[:1]))
    active = set()
    quiet = []
    for i, (race, _, slots) in enumerate(series):
        j = bisect_left(slots, cutoff)
        last = slots[j - 1] if j else -1
        if last >= cutoff - 10:
            active.add(race)
        else:
            quiet.append((i, race, last))
    # For a quiet question, any activity in its race must come from a peer.
    return [(i, last, race in active, following[race] in active)
            for i, race, last in quiet]


def allocation(scores, counts, capacity):
    """Inclusion probability per question. A row may represent many questions."""
    if type(capacity) is not int or capacity < 0:
        raise ValueError("Capacity must be a nonnegative integer")
    sizes = Counter()
    scores = tuple(scores)
    for score, count in zip(scores, counts, strict=True):
        if type(count) is not int or count <= 0:
            raise ValueError("Invalid multiplicity")
        sizes[score] += count
    rates = {}
    for score in sorted(sizes, reverse=True):
        take = min(capacity, sizes[score])
        rates[score] = Fraction(take, sizes[score])
        capacity -= take
    return [rates[s] for s in scores]


def tie_range(rates, counts, hits):
    """All boundary ties share one score. Bound their contribution without sorting by outcome."""
    certain = sum(y for p, y in zip(rates, hits, strict=True) if p == 1)
    tied = [(p, n, y) for p, n, y in zip(rates, counts, hits, strict=True) if 0 < p < 1]
    places = sum(p * n for p, n, _ in tied)
    active = sum(y for _, _, y in tied)
    inactive = sum(n - y for _, n, y in tied)
    return certain + max(0, places - inactive), certain + min(places, active)


def score(rows, counts, hits, capacity):
    """Evaluate each policy on this one simultaneous risk set."""
    if any(y not in (0, w) for w, y in zip(counts, hits, strict=True)):
        raise ValueError("Each row groups identical question histories")
    own = [last for _, last, _, _ in rows]
    peer = [(flag, last) for _, last, flag, _ in rows]
    other = [(control, last) for _, last, _, control in rows]
    # A diagnostic added after seeing the capacity contrast.
    guard = [(last >= 0, flag, last) for _, last, flag, _ in rows]
    n = sum(counts)
    seats = min(n, capacity)
    out = Counter(checks=1, eligible=n, seats=seats, hits=sum(hits))
    out["random"] = Fraction(seats * sum(hits), n) if n else 0
    out["flagged"] = sum(w for s, w in zip(peer, counts, strict=True) if s[0])
    out["flagged_hits"] = sum(y for s, y in zip(peer, hits, strict=True) if s[0])
    weights = {}
    for name, order in (("own", own), ("peer", peer), ("other", other), ("guard", guard)):
        w = weights[name] = allocation(order, counts, capacity)
        out[name] = sum(p * y for p, y in zip(w, hits, strict=True) if y)
        out[name + "_min"], out[name + "_max"] = tie_range(w, counts, hits)
    delta = [a - b for a, b in zip(weights["peer"], weights["own"])]
    out["changed"] = int(any(delta))
    for d, n_i, y, last in zip(delta, counts, hits, own):
        if d > 0:
            out["moved"] += d * n_i
            out["gained"] += d * y
            if last == -1:
                out["new_unseen"] += d * n_i
                out["hits_unseen"] += d * y
        elif d < 0:
            out["lost"] -= d * y
    return out


def study(lag=0, capacities=CAPACITIES):
    if lag not in (0, 10, 60):
        raise ValueError("Use a lag of 0, 10 or 60 seconds")
    days = defaultdict(list)
    for day, race, count, slots in panel():
        days[day].append((race, count, slots))
    # Match the seven evaluation dates of the earlier probability exercise.
    dates = sorted(days)[3:]
    daily = {k: {day: Counter() for day in dates} for k in capacities}
    for day in dates:
        series = days[day]
        for second in CHECKS:
            rows = candidates(series, (second - lag) // 5)
            counts, hits = [], []
            for i, *_ in rows:
                _, n, tape = series[i]
                # Keep the target fixed even when the input clock moves.
                j = bisect_left(tape, second // 5)
                counts.append(n)
                hits.append(n if j < len(tape) and tape[j] < second // 5 + 2 else 0)
            for k in daily:
                daily[k][day].update(score(rows, counts, hits, k))
    return daily


def total(days):
    result = Counter()
    for day in days.values():
        result.update(day)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--lag", type=int, choices=(0, 10, 60), default=0,
                     help="Age the entire input including the quiet screen, in seconds")
    args = cli.parse_args()
    daily = study(args.lag, (1, 10) if args.lag else CAPACITIES)
    main_row = total(daily[10])
    print(f"{main_row['eligible']:,} quiet question-windows, {main_row['hits']} active")
    print("Seats   Random    Recent     Peer     Other   Recent range   Peer range")
    for k, days in daily.items():
        r = total(days)
        scores = " ".join(f"{float(r[s]):8.2f}" for s in ("random", "own", "peer", "other"))
        print(f"{k:5} {scores}      {r['own_min']}-{r['own_max']}          {r['peer_min']}-{r['peer_max']}")
    r = main_row
    print(f"10 seats: {r['seats']} places, allocations change at {r['changed']}/{r['checks']} checks")
    print(f"Expected hits gained {float(r['gained']):.2f}, lost {float(r['lost']):.2f}")
    print(f"New weight on previously unseen questions: {float(r['new_unseen']):.2f} of "
          f"{float(r['moved']):.2f} moved places, capturing {float(r['hits_unseen']):.2f} hits")
    print(f"Activity given a peer flag: {r['flagged_hits']}/{r['flagged']}, "
          f"without: {r['hits'] - r['flagged_hits']}/{r['eligible'] - r['flagged']}")
    print(f"Keep previously active questions ahead (post hoc): {float(r['guard']):.2f} hits")
    print("Date          Hits    Recent      Peer")
    for day, d in daily[10].items():
        print(f"{day} {d['hits']:7} {float(d['own']):9.2f} {float(d['peer']):9.2f}")


if __name__ == "__main__":
    main()
