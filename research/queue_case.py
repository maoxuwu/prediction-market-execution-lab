"""One Seoul election market, 2026-06-03. Derived figures and credits in docs/queue-case.md."""

import argparse
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

D = Decimal


@dataclass(frozen=True)
class Quote:
    bid: Decimal
    size: Decimal
    ask: Decimal
    offered: Decimal


# End-of-minute YES prices in dollars and sizes in shares, starting at 18:45 UTC.
# pmxt, adapted from Joseph3222's minute archive, CC BY 4.0.
BOOK = tuple(Quote(*map(D, row.split())) for row in (
    ".500 39214.86 .501 127",
    ".500 961.69 .501 53",
    ".437 90 .498 7.04",
    ".510 441.87 .539 602.92",
    ".560 49294.95 .589 954.77",
    ".600 47299.52 .610 1154.93",
))

# Time Seventeen, OrderFilled, CC BY 4.0. Aggregates for a single order on that UTC day.
# Per group: number of rows, shares. A separate incoming summary has a different price.
BEFORE = (1, D('273.40'))            # passive, before 18:45
OPENING = (1, D('138.16'))           # passive, [0, 10) seconds
FLOW = (7, D('38253.162'))           # passive, [10, 60) seconds
LATER = (3, D('961.69'))             # passive, from +60 s to day end
INCOMING = (1, D('10373.58'))        # own incoming order, outside the passive counts
OTHER = (1, D('53'))                 # separate NO bid at 49.9 cents in [10, 60)


def shares(text):
    try:
        value = D(text)
        if value.is_finite() and 0 <= value <= 10**9 and value.as_tuple().exponent >= -6:
            return value
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError("Enter 0 to 1 billion shares with at most six decimal places")


def queue_fill(order, ahead, volume):
    """Price-time scenario with no further changes ahead and no trade through this level."""
    if min(order, ahead, volume) < 0:
        raise ValueError("Quantities must be nonnegative")
    return min(order, max(D(0), volume - ahead))


def paired(yes, no, quote, exit_bid):
    """Pair at a conditional one-dollar payout. Mark residual YES at the later bid."""
    if not 0 <= no <= yes:
        raise ValueError("This example only marks a YES residual")
    return no * (quote.ask - quote.bid), (yes - no) * (exit_bid - quote.bid)


def dollars(value):
    return ("-" if value < 0 else "") + f"${abs(value):f}"


def report(size, departed):
    start, end = BOOK[0], BOOK[-1]
    if not 0 < size <= min(start.offered, end.size):
        raise ValueError("Size must fit both displayed prices (0 < size <= 127)")
    if not 0 <= departed <= start.size:
        raise ValueError("Departures cannot exceed the initial displayed size")
    flow = FLOW[1]
    excess = start.size - flow
    filled = queue_fill(size, start.size - departed, flow)
    pair, residual = paired(flow, OTHER[1], start, end.bid)
    print("Seoul | June 3, 2026 UTC | gross quote marks, no fees")
    print(f"One existing order bought {flow} YES at ${start.bid} in {FLOW[0]} passive fills.")
    print(f"The initial display exceeds that flow by {excess} shares. Next display was {BOOK[1].size}.")
    print(f"A full {size} needs {excess + size} shares to leave first.")
    print(f"Removing {departed} gives a fill of {filled} and a five-minute mark of {dollars(filled * (end.bid - start.bid))}.")
    for minute in (2, 5):
        quote = BOOK[minute]
        if size <= quote.size:
            value = dollars(size * (quote.bid - start.ask))
            print(f"Buying {size} at ${start.ask} would mark to {value} at +{minute}m.")
        else:
            print(f"At +{minute}m only {quote.size} shares quoted at the best bid")
    print(f"A combined position would show {dollars(pair)} on pairs and {dollars(residual)} on residual YES.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=shares, default=D(50), help="shares to request")
    parser.add_argument("--departed", type=shares, default=D(0), help="shares ahead removed before the flow")
    args = parser.parse_args()
    try:
        report(args.size, args.departed)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
