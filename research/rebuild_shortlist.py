"""Optional reconstruction from the two catalogs and ten minute files in docs/shortlist.md."""

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from . import rebuild_thin_bids as source
from .shortlist import Basket, LOT, read

U = source.UNIT


def shortlist(book, markets, t):
    """Two highest mirrored midpoints. Leave the shortlist empty at a tie for the last place."""
    ranked = []
    excluded = []
    for k in markets:
        pair = source.pair(book, k, t)
        if pair:
            bid, ask, _, size = pair[1]
            ranked.append((bid + ask, k, ask, size))
        else:
            yes, no = book.get((k, t, 1)), book.get((k, t, 0))
            if yes and no:
                excluded.append(min(yes[0], U - no[1]))
    ranked.sort(reverse=True)
    if len(ranked) < 2:
        return [], 0, "sparse"
    if len(ranked) > 2 and ranked[1][0] == ranked[2][0]:
        return [], 0, "tie"
    second_ask = ranked[1][2]
    # A tie for first does not identify a unique second. Compare to the higher ask then.
    if ranked[0][0] == ranked[1][0]:
        second_ask = max(second_ask, ranked[0][2])
    return ranked, int(any(p > second_ask for p in excluded)), "ranked"


def entry(pair):
    cost = Decimal(0)
    for _, k, ask, size in pair:
        if size < LOT * U or LOT * ask < U:
            return None
        p = Decimal(ask) / U
        cost += LOT * (p + Decimal("0.04") * p * (1 - p))
    return cost if cost < LOT else None


def recheck(book, pair, t):
    count = 0
    for _, k, limit, _ in pair:
        view = source.pair(book, k, t + 60)
        if not view:
            return "missing"
        _, ask, _, size = view[1]
        count += int(ask <= limit and LOT * ask >= U and size >= LOT * U)
    return ("none", "one", "both")[count]


def intents(by_race, book):
    counts = Counter()
    orders = []
    for race, markets in by_race.items():
        for t in source.TIMES:
            ranked, warning, flag = shortlist(book, markets, t)
            counts[flag] += 1
            if not ranked:
                continue
            pair = ranked[:2]
            counts["cheap"] += int(pair[0][2] + pair[1][2] < U)
            no_quotes = [(0, k, *book[k, t, 0][1::2]) for _, k, _, _ in pair]
            counts["two_no"] += int(entry(no_quotes) is not None)
            cost = entry(pair)
            if cost is not None:
                orders.append((race, t, len(ranked), cost, warning, pair))
    return orders, counts


def attach(day, orders, book, outcomes):
    for race, t, size, cost, warning, pair in orders:
        results = [outcomes[k] for _, k, _, _ in pair]
        if any(y not in (0, 1) for y in results):
            raise ValueError(f"Missing settlement for {day} race {race}")
        yield Basket(day, race, t, size, cost, sum(results), warning, recheck(book, pair, t))


def catalog(db, path):
    records = db.execute("""
        SELECT r.market, CASE WHEN p.closed=1 AND p.y=[1,0] THEN 1
                              WHEN p.closed=1 AND p.y=[0,1] THEN 0 END
        FROM roster r JOIN (
            SELECT clob_token_ids[1] a, clob_token_ids[2] b, closed,
                   try_cast(outcome_prices AS DOUBLE[]) y
            FROM read_parquet(?) WHERE outcomes=['Yes','No']
        ) p ON r.y=p.a AND r.n=p.b
    """, [str(path)]).fetchall()
    if len(records) != 2839 or len(dict(records)) != 2839:
        raise ValueError("Settlement roster mismatch")
    return dict(records)


def members(db, day):
    races = defaultdict(list)
    for k, race in db.execute("SELECT market,race_no FROM roster WHERE day=?", [day]).fetchall():
        races[race].append(k)
    return races


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    root = parser.parse_args().folder
    import duckdb
    with duckdb.connect(config={"threads": 1}) as db:
        source.archive.catalog(db, root / "markets.parquet")
        early = root / "markets_full.parquet"
        source.directory(db, early)
        outcomes = catalog(db, early)
        rebuilt = []
        total = Counter()
        for day, files in source.FILES["partitions"].items():
            utc = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
            path = root / f"date={utc}" / "data_0.parquet"
            source.archive.check_file(path, files["book"])
            book = source.quotes(db, day, path)
            rows, counts = intents(members(db, day), book)
            total.update(counts)
            rebuilt.extend(attach(day, rows, book, outcomes))
    if total != Counter(sparse=6386, tie=20, ranked=2234, cheap=581, two_no=0):
        raise ValueError(f"Coverage changed {total}")
    if sorted(rebuilt, key=lambda b: (b.day, b.race, b.second)) != read():
        raise ValueError("Selected baskets changed")
    print(len(rebuilt), "baskets verified")


if __name__ == "__main__":
    main()
