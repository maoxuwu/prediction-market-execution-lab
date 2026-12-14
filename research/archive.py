"""Read the pinned PolyOrderbooks release. Select by clock before validating quotes."""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

SECOND = 1_000_000
Ladder = tuple[tuple[Decimal, Decimal], ...]
# PolyOrderbooks (2026), v1.0.1, https://doi.org/10.5281/zenodo.22084977
FILES = {
    "5m": "166822b28caa160bb8321c548a8d2ef02b15ae0f06975dd05fced7f4ae118d11",
    "15m": "d86191506e416026f460338b1b238c628b3fcee37f468e646b3a2256bd0be959",
    "4h": "b31a73e7e738b7db0d5a650a8795cd17bc79fcf8aeed74e25b4760eadc50e342",
}


@dataclass(frozen=True)
class Snapshot:
    stamp: int | None
    status: str
    asks: Ladder = ()


@dataclass
class Market:
    term: str
    coin: str
    end: int  # UTC microseconds
    books: dict[tuple[str, int], Snapshot] = field(default_factory=dict)

    def at(self, side: str, lead: int, age: int) -> Snapshot:
        book = self.books.get((side, lead), Snapshot(None, "missing_token"))
        if book.stamp is None:
            return book
        elapsed = self.end - lead * SECOND - book.stamp
        if elapsed < 0:
            raise ValueError("future observation")
        if elapsed > age * SECOND:
            return Snapshot(book.stamp, "stale")
        return book


def ladder(prices, sizes, best, *, bid: bool) -> Ladder:
    if prices is None or sizes is None or len(prices) != len(sizes):
        raise ValueError("unaligned ladder")
    if (prices[0] if prices else None) != best:
        raise ValueError("best price disagrees with ladder")
    levels: dict[Decimal, Decimal] = {}
    last = None
    for p, q in zip(prices, sizes):
        if p is None or q is None:
            raise ValueError("null level")
        price, size = Decimal(str(p)), Decimal(str(q))
        if not price.is_finite() or not size.is_finite() or not 0 <= price <= 1 or size <= 0:
            raise ValueError("invalid level")
        if last is not None and (price > last if bid else price < last):
            raise ValueError("unordered ladder")
        levels[price] = levels.get(price, Decimal(0)) + size
        last = price
    return tuple(levels.items())


def snapshot(stamp, bp, bq, ap, aq, bid, ask, crossed) -> Snapshot:
    if stamp is None:
        return Snapshot(None, "no_prior")
    try:
        bids = ladder(bp, bq, bid, bid=True)
        asks = ladder(ap, aq, ask, bid=False)
    except (ValueError, InvalidOperation):
        return Snapshot(stamp, "malformed")
    locked = bool(bids and asks and bids[0][0] >= asks[0][0])
    if crossed is not locked:
        return Snapshot(stamp, "flag_mismatch")
    if locked:
        return Snapshot(stamp, "crossed")
    return Snapshot(stamp, "ok", asks)


# Group only narrow time columns. Join the ladders AFTER the as-of selection.
# A tied latest stamp returns multiple rows, so the caller can reject that key.
PICK = """
WITH events AS (
    SELECT market_slug, outcome, epoch_us(captured_at) AS stamp,
           epoch_us(market_end_at) AS finish
    FROM read_parquet(?)
), picked AS (
    SELECT market_slug, outcome, lead_s,
           max(stamp) FILTER (WHERE stamp <= finish - lead_s * 1000000) AS chosen
    FROM events CROSS JOIN unnest(?) AS clocks(lead_s)
    GROUP BY market_slug, outcome, lead_s
)
SELECT p.market_slug, p.outcome, p.lead_s, p.chosen, b.bid_prices, b.bid_sizes,
       b.ask_prices, b.ask_sizes, b.best_bid, b.best_ask, b.crossed
FROM picked p LEFT JOIN read_parquet(?) b
    ON p.market_slug = b.market_slug AND p.outcome = b.outcome
    AND p.chosen = epoch_us(b.captured_at)
"""


def read_file(db, path: str, term: str, leads: list[int]) -> dict[str, Market]:
    markets = {}
    tokens = {}
    rows = db.execute("""
        SELECT DISTINCT market_slug, coin, epoch_us(market_end_at), contract_length,
                        outcome, token_id
        FROM read_parquet(?)
    """, [path]).fetchall()
    for slug, coin, end, length, side, token in rows:
        market = markets.setdefault(slug, Market(term, coin, end))
        if (not slug or not coin or not token or end is None or side not in ("Up", "Down")
                or (length, coin, end) != (term, market.coin, market.end)
                or tokens.setdefault((slug, side), token) != token):
            raise ValueError("ambiguous market metadata")
    if len(set(tokens.values())) != len(tokens):
        raise ValueError("reused token identity")
    cursor = db.execute(PICK, [path, leads, path])
    while rows := cursor.fetchmany(256):
        for slug, side, lead, stamp, *fields in rows:
            books = markets[slug].books
            key = side, lead
            if key in books:
                books[key] = Snapshot(stamp, "duplicate")
            else:
                books[key] = snapshot(stamp, *fields)
    return markets


def load(directory: Path, leads: list[int]) -> dict[str, Market]:
    paths = {}
    for term, expected in FILES.items():
        path = (directory / f"updown_{term}.parquet").resolve()
        if any(c in str(path) for c in "*?[") or not path.is_file():
            raise ValueError(f"expected a local file without glob characters: {path}")
        with path.open("rb") as stream:
            digest = sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch: {path.name}")
        paths[term] = str(path)

    import duckdb  # Optional. No download or extension installation in the study.

    result = {}
    config = {"threads": 2, "memory_limit": "750MB", "autoload_known_extensions": False,
              "autoinstall_known_extensions": False}
    with duckdb.connect(":memory:", config=config) as db:
        for term, path in paths.items():
            batch = read_file(db, path, term, leads)
            if result.keys() & batch.keys():
                raise ValueError("market appears in multiple files")
            result.update(batch)
    return dict(sorted(result.items()))
