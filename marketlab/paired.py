"""Two separate NO buys followed by an offline rebuild of the wallet.

Displayed depth determines a request. Only the fictional terminal statements
below can supply fills. Each scenario starts from a fresh temporary database.
"""

from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .depth import Level, _exact_calculation, sweep
from .journal import Balance, Buy, History, IntentJournal, OrderRecord, Trade
from .ledger import Fill, Ledger


def _credits(cents: int) -> Decimal:
    if type(cents) is not int or cents < 0:
        raise ValueError("expected nonnegative integer cents")
    return Decimal(f"{cents}e-2")


def rebuild(journal: IntentJournal, wallet: str, initial_cents: int) -> Ledger:
    """Start flat. Reconcile every opening and close, including zero fills."""
    ledger = Ledger(_credits(initial_cents))
    for opening, history in journal.resolved_buys(wallet):
        sign = 1 if history.side == "YES" else -1
        market = history.market
        if (ledger.cash != _credits(opening.cash_cents)
                or ledger.position(market) != sign * opening.shares):
            raise ValueError("opening cash or inventory disagrees with prior fills")
        previous = -1
        for trade in sorted(history.trades, key=lambda x: x.at):
            if trade.at == previous:
                raise ValueError("FIFO needs an execution sequence for tied timestamps")
            previous = trade.at
            # Fill numbers are local to an order. JSON avoids separator collisions.
            key = json.dumps([wallet, trade.order_id, trade.fill_id])
            ledger.apply(Fill(key, market, history.side, trade.quantity,
                              _credits(trade.price_cents), _credits(trade.fee_cents)))
        if (ledger.cash != _credits(history.closing.cash_cents)
                or ledger.position(market) != sign * history.closing.shares):
            raise ValueError("projected wallet disagrees with the closing observation")
    return ledger


# A and B are separate award contracts. Fees are one cent per share.
# In each scenario the journal receives explicit account facts in cents.
WALLET = "awards"
OPEN = Balance(10, 1000, 0)
A = Buy(WALLET, "A", "NO", 8, 36, 20)
FIRST = History("page-A", WALLET, "A", "NO", 10, Balance(21, 716, 8), True,
                (OrderRecord("order-A", A, 12, True, 8),),
                (Trade("1", "order-A", 14, 3, 32, 3),
                 Trade("2", "order-A", 15, 5, 36, 5)))
B_OPEN = Balance(22, 716, 0)
B = Buy(WALLET, "B", "NO", 8, 60, 30)
TWO = History("page-B", WALLET, "B", "NO", 22, Balance(31, 600, 2), True,
              (OrderRecord("order-B", B, 24, True, 2),),
              (Trade("1", "order-B", 25, 2, 57, 2),))
EIGHT = replace(TWO, closing=Balance(31, 240, 8),
                orders=(OrderRecord("order-B", B, 24, True, 8),),
                trades=(*TWO.trades, Trade("2", "order-B", 26, 6, 59, 6)))
ZERO = replace(TWO, closing=Balance(31, 716, 0),
               orders=(OrderRecord("order-B", B, 24, True, 0),), trades=())
SMALL = replace(TWO, orders=(OrderRecord("order-B", replace(B, quantity=2), 24, True, 2),))

# Second ask in cents, top only, independent evidence (None means no submission).
CASES = {
    "Top only": (59, True, SMALL),
    "Above limit": (61, False, SMALL),
    "Partial fill": (59, False, TWO),
    "Full fill": (59, False, EIGHT),
    "Zero fill": (59, False, ZERO),
    "Stale quote": (None, False, None),
}


@_exact_calculation
def run(path: Path, case: str) -> tuple[int, Ledger]:
    """Record two isolated buys, lose the second reply, then rebuild from disk."""
    next_ask, top_only, statement = CASES[case]
    # Size both legs for their worst debits. At most 8 * (37 + 61) cents.
    if A.quantity * (A.limit_cents + B.limit_cents + 2) > OPEN.cash_cents:
        raise ValueError("cannot prefund both legs")
    with IntentJournal(path) as journal:
        journal.prepare("first", A, OPEN)
        if not journal.mark_maybe_sent("first", at=11):
            raise ValueError("scenario needs a fresh journal")
        if journal.recover("first", FIRST) != "MATCHED_ORDER":
            raise ValueError("first buy unresolved")
        ledger = rebuild(journal, WALLET, OPEN.cash_cents)
        if next_ask is None:
            return 0, ledger  # The quote failed the freshness check before preparation.
        asks = (Level(_credits(57), 2), Level(_credits(next_ask), 8))
        desired = min(-ledger.position("A"), int(ledger.cash // _credits(B.limit_cents + 1)))
        plan = sweep(asks[:1] if top_only else asks, desired, ledger.cash,
                     _credits(1), limit_price=_credits(B.limit_cents))
        request = replace(B, quantity=plan.quantity)
        journal.prepare("second", request, B_OPEN)
        if not journal.mark_maybe_sent("second", at=23):
            raise ValueError("second buy blocked")

    with IntentJournal(path) as restarted:
        if restarted.mark_maybe_sent("second", at=24):
            raise RuntimeError("lost reply granted a second permission")
        partial = replace(statement, complete=False, trades=())
        if restarted.recover("second", partial) != "POSSIBLY_SENT":
            raise RuntimeError("history was incomplete")
        if restarted.recover("second", statement) != "MATCHED_ORDER":
            raise ValueError("statement does not explain the second buy")

    # A crash here loses no confirmed fills. The ledger is a fresh projection.
    with IntentJournal(path) as reader:
        return request.quantity, rebuild(reader, WALLET, OPEN.cash_cents)


def repair(ledger: Ledger) -> None:
    """Hypothetical offset outside the journal's isolated buy model."""
    a, b = -ledger.position("A"), -ledger.position("B")
    if not 0 <= b <= a:
        raise ValueError("this repair covers excess NO on A only")
    if a > b:
        ledger.apply(Fill("what-if", "A", "YES", a - b, _credits(69), _credits(a - b)))


def main() -> None:
    print("NO on A and NO on B | first buy 8 | opening cash 10.00")
    print("Reason         B request  B fill  Unpaired A    Cash  Realised  Open cost")
    with TemporaryDirectory() as tmp:
        for label in CASES:
            requested, ledger = run(Path(tmp) / f"{label}.db", label)
            filled = -ledger.position("B")
            unpaired = -ledger.position("A") - filled
            print(f"{label:14} {requested:9} {filled:7} {unpaired:11} "
                  f"{ledger.cash:7.2f} {ledger.realized_pnl:9.2f} {ledger.remaining_cost:10.2f}")
        with IntentJournal(Path(tmp) / "Top only.db") as journal:
            print("\nTop-only case | final P&L including costs")
            print("Action           A alone   B alone   Neither      Both")
            for offset in (False, True):
                values = []
                for a, b in (("YES", "NO"), ("NO", "YES"), ("NO", "NO"), ("YES", "YES")):
                    ledger = rebuild(journal, WALLET, OPEN.cash_cents)
                    if offset:
                        repair(ledger)
                    ledger.settle("A", a)
                    ledger.settle("B", b)
                    values.append(f"{ledger.realized_pnl:+9.2f}")
                print(f"{'Buy 6 YES A' if offset else 'Hold':14}", *values)


if __name__ == "__main__":
    main()
