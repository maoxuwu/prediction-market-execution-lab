# Measurement and settlement assumptions

## Revisions and look-ahead

Suppose a report about whether a measure *passes* is published at second 25 and first received at 28. A corrected version of that publication arrives at 44. A separate report concerns whether the measure *takes effect*. Someone entering at second 40 could use the original report about passage. Attributing the correction to that decision would leak information acquired four seconds later. The other proposition has a different payoff even if both refer to the same measure.

The [as-of query](../marketlab/evidence.py) uses integer elapsed seconds on a common timeline, one source per stream, exact proposition identity and a maximum source age. Re-reading an old release cannot extend its age. Conflicts within the selected publication and version raise an error. A superseded version is outside that check. Run `python3 -m unittest discover -s tests -p 'test_evidence.py' -v` to inspect these cases.

The [budget replay](decision-replay.md) takes a pass receipt as an input. An external price is a different observation. The lab does not infer a resolved outcome from a price or treat a reference quote as a calibrated probability. A real feed also needs clock and identity validation.

## The denominator in an exit rate

Consider two mature lots of six and four units and a young lot of two. With a ten-second horizon, six of the ten mature units exited normally within the horizon, one was closed by a repair and three were still held at their respective deadlines. The normal-exit fraction is **6/10**. A later normal sale can improve cash today while leaving yesterday's within-horizon statistic unchanged. The two young units can enter the denominator once their entire window has elapsed.

The [cohort tests](../tests/test_cohorts.py) exercise FIFO attribution, eligibility at the deadline and partial exits. A unit-weighted fraction answers a turnover question. An order-weighted fraction or the median age of completed trades would answer a different one.

Run `python3 -m marketlab.cohorts`. At seconds 0 and 4, buy six and four units. At 5, exit four normally. At 6, repair one. At 11, exit three normally. At 18, add two. Observe through second 20. The sale at 11 closes one first-lot share too late for its deadline, then two second-lot shares in time.

| Unit costs in cents | Normal exits | Cost at entry | Cost left at deadlines | Cent-seconds | Mean fraction tied up |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 then 90 | 6 / 10 | 420 | 190 | 3,420 | 81.43% |
| 90 then 10 | 6 / 10 | 580 | 110 | 3,580 | 61.72% |

Multiply each mature unit's entry cost by its seconds held, capped at ten. The first lot contributes 4 × 5 + 6 + 10 = 36 share-seconds and the second 2 × 7 + 2 × 10 = 34. In the first row the fraction is (36 × 10 + 34 × 90) / (420 × 10). At the exact deadline an exit reduces outstanding basis but frees no earlier time. Both exit types release the original basis. Any replacement inventory needs a fresh entry.

Use whole-cent, fee-inclusive costs per unit. Missing cost on any mature entry leaves the capital report unavailable. Zero initial cost or a zero horizon makes the fraction undefined. Input flows are unique events in receipt order. Calendar time includes downtime. The statistic weights each lot's own horizon, so the two deadline balances need not coexist. The second row has higher absolute cost-time despite its lower fraction. Neither measure gives portfolio return, free cash, marked value or missed trading opportunities.

## When the reply goes missing

An order is saved, the process starts a submission and the acknowledgement never arrives. The wallet might already hold the shares. Run `python3 -m marketlab.recovery_demo` to see the [journal](../marketlab/journal.py) reopen and evaluate fictional account records.

The exercise follows a single buy in a wallet that starts with no opposite-side inventory. Cash, prices and fees are in integer cents. The journal records the requested terms and opening balance as `PREPARED`. Before an order could leave, one caller must commit a transition to `POSSIBLY_SENT`. A crash on either side of the outbound call can leave that same state. Recovery can check evidence repeatedly without sending another order.

| Evidence available after restart | Journal outcome |
| --- | --- |
| A unique terminal order matches the original terms and time window. Its fills, fees, cash change and share change reconcile. | `MATCHED_ORDER`. A terminal partial fill accounts for the quantity that actually traded. |
| Final order and fill histories start at or before the opening balance and run through a closing observation strictly after expiry. There is no order or fill in that window and cash and shares agree with the opening balance. | `NO_EFFECT`. The original permission remains consumed. Whether a request reached the venue can still be unknown. |
| History is incomplete, two records fit, a matching order is still open, or the wallet disagrees with the fills. | `POSSIBLY_SENT`. The journal keeps the original intent unresolved. |

For instance, an opening at 10, send permission at 11 and expiry at 30 require empty history covering at least 10 through 31 on this integer clock. Starting at 11 misses a gap. A terminal zero-fill record is a matched order. Expiry alone cannot rule out fills. The caller must attest that all pages are final through the closing balance and that both balances belong to this wallet, market and side. Page exhaustion alone cannot guarantee either. The balance object contains no account identifier.

The SQLite transaction grants **at most one permission per intent in this database**. A caller could crash before it uses that permission. The database cannot commit a remote submission atomically or police a caller outside the protocol. A repeat with identical terminal proof is idempotent. There is no at-least-once delivery or exactly-once execution guarantee. Other structured buys in the same wallet wait for reconciliation. A new opening must be strictly later than every prior resolved close. A stale preparation remains recorded and requires a fresh snapshot and ID. Never reset a possibly sent intent to prepared.

The paired example reads durable proofs in a single query, rechecks them and constructs a fresh ledger from flat inventory. An outstanding send, an opaque legacy claim, conflicting opening balance or tied execution times block a full projection. A preparation without permission produces no fill. The key combines wallet, order ID and order-local fill ID. Only confirmed trades become lots, with integer cents converted exactly and the **total** fee of each fill carried once. The [restart tests](../tests/test_paired.py) stop a child process after permission and after proof commit.

The [FIFO account example](../marketlab/ledger.py) starts one step later, from verified fills. A partially matched buy can both close old lots and open a new one. Each side's actual fill fee is allocated to the matched or remaining units. After every event, cash plus remaining acquisition cost equals initial capital plus realised P&L. A market-value estimate would also include the unrealised gain or loss on current inventory.

## When two NOs are a hedge

Suppose two separate contracts ask whether organisation A and organisation B win an award. Buy one NO on each. The hypothetical payout matrix follows directly from the two written contracts.

| Settlement state | A NO pays | B NO pays | Total payout |
| --- | ---: | ---: | ---: |
| A alone wins | 0 | 1 | 1 |
| B alone wins | 1 | 0 | 1 |
| Neither wins | 1 | 1 | 2 |
| Both win | 0 | 0 | 0 |

If the award permits joint winners, the last row belongs in the analysis. A package price of 0.90 can still lose its full cost. If the terms exclude joint winners and both orders fill, the same package has a minimum payout of 1 before fees. If only the first order fills, the paired floor no longer applies. Settlement compatibility and execution completeness are separate requirements.

[How long did both offers last?](pair-windows.md) applies this question to two NO offers in 56 Polymarket primary races. In one case the cheaper side lost most of its size in 224 ms while its price stayed the same.

[Can both favourites lose?](shortlist.md) follows two YES contracts through a runoff. One inconsistent quote changed which candidates made the list and the sign of the result.

### Six unpaired shares, three explanations

Run `python3 -m marketlab.paired`. Two NO buys target eight units each. A wallet with 10 can reserve 8 × (0.36 + 0.60 + 0.02) = 7.84 across both limits. A fills three at 0.32 and five at 0.36, costing 2.84 with fees. A fresh quote for B shows two at 0.57 and eight at 0.59. The B limit is 0.60.

| B decision or event | Requested | Filled | NO A in excess | Cash |
| --- | ---: | ---: | ---: | ---: |
| Use the best level only | 2 | 2 | 6 | 6.00 |
| Second level moves to 0.61 before sizing | 2 | 2 | 6 | 6.00 |
| Request across levels, terminal partial fill | 8 | 2 | 6 | 6.00 |
| Request across levels, complete fill | 8 | 8 | 0 | 2.40 |
| Terminal order, no fill | 8 | 0 | 8 | 7.16 |
| Quote fails the freshness check | 0 | 0 | 8 | 7.16 |

Every submitted B order loses its reply. The demo reopens the journal, rejects a second send, receives incomplete history and finally reconciles a terminal statement. In the first three rows the two B shares cost 1.16. Cash is 6, open cost is 4 and realised profit is zero. Different contracts do not redeem together.

Now either hold, or suppose six YES on A can be bought at 0.69 with 0.01 per share in fees. This hypothetical repair happens on a separate ledger projection, outside the isolated-buy journal. It requires 4.20 upfront. Six same-contract pairs redeem for 6 and retire 2.10 of old FIFO basis. Cash rises to 7.80, realised P&L is −0.30 and remaining cost is 1.90.

| Action | A alone | B alone | Neither | Both |
| --- | ---: | ---: | ---: | ---: |
| Hold to settlement | −2.00 | +4.00 | +6.00 | −4.00 |
| Repair, then settle | −0.20 | −0.20 | +1.80 | −2.20 |

The repair reduces exposure to A while giving up upside. These are final P&Ls including all fees in the example. There is no assumed probability for any row, no promise of repair liquidity and no allowance for voids or refunds. Different settlement terms require a new payout matrix.

### What a static sweep can promise

In the [single-contract demo](../README.md#run-the-experiment), the original NO side has four at 0.51 and more at 0.54. For five NO, best ask is 0.51, volume-weighted price 0.516, marginal price 0.54 and the chosen limit 0.54. The planned pair debit is 4.48, but reserving the full two limits plus fees takes 4.60. With only 4.48 in cash and all five NO now offered at 0.54, just four fit after paying 1.85 for YES. Final P&L is +0.95 if YES wins and −0.05 otherwise. The [depth tests](../tests/test_depth.py) reproduce this distinction. Supply each level once. Duplicate rows count as additional liquidity.
