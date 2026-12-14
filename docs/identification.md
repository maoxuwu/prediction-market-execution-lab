# Can an order log tell us whether a higher cap would help?

**Only sometimes.** In this experiment we know the full decision tape and all original requests and fills. We hide some books at order arrival, then ask which changes in net profit are still possible. The exercise measures information lost by logging. It does not estimate how often a market behaves this way.

```sh
python3 -m marketlab.bounds
```

Write `11/6` for a total cap of 11 credits and a cumulative cap of 6 per trial. Each policy starts with its own copy of the same wallet. All decisions use the [same receipt times, decision books and reservation rule](decision-replay.md). Each request reserves 0.90 per share. At arrival, buy the cheapest eligible shares up to the request, pay 0.02 per share in fees, then release unused reservations. Net is shares bought minus all debits, conditional on every share paying one.

## Two markets with the same evidence

Start with the [README example](../README.md). The eligible arrival sizes are 0, 10, 5 and 3. Both original logs request 6, 6, 6 and 3, buy 0, 6, 5 and 3 and pay 10.81 for 14 shares. Even the price of every executed share is identical.

Raise the trial cap to 14. After Heron fills zero, the new rule requests 12 Otter and buys 10. What happens to the rest of the wallet depends on **which prices survived**.

| Otter split at 0.68 / 0.82 | Otter debit | Total allowance left | Lynx bought | Marten bought | New net | Change from 3.19 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 / 4 | 7.56 | 3.44 | 3 | 1 | 3.17 | −0.02 |
| 7 / 3 | 7.42 | 3.58 | 3 | 1 | 3.31 | +0.12 |
| 8 / 2 | 7.28 | 3.72 | 4 | 0 | 3.52 | +0.33 |
| 9 / 1 | 7.14 | 3.86 | 4 | 0 | 3.66 | +0.47 |

In the first row, four Lynx would cost 3.20 at the displayed price including fees. Requesting four requires **3.60**. The rule can request only three. Their 2.40 debit leaves 1.04, enough to request one Marten. In the last row, the fourth Lynx fits and only 0.66 remains. All four splits are feasible when tiers can thin separately. Only the last split keeps the cheapest ten shares.

## What the log identifies

Return to the [original tape](decision-replay.md#what-the-strategy-knew), which has different fills. First allow each missing book to retain the cheapest *d* eligible shares, from none to all. Treat prices over 0.88 as irrelevant. On each path both policies face the same arrivals. A world is one complete choice of arrivals across the four windows.

| Caps changed | Change on known tape | Compatible worlds | Distinct changes | Minimum | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| 11/6 → 11/14 | +0.32 | 588 | 8 | 0.00 | +0.44 |
| 28/6 → 28/14 | +3.66 | 294 | 74 | 0.00 | +3.66 |
| 11/6 → 28/6 | +0.13 | 588 | 2 | 0.00 | +0.13 |
| 11/14 → 28/14 | +3.47 | 1,080 | 224 | 0.00 | +3.47 |

**Check 588 by hand.** In the first row, Heron fills zero against a positive request, so its eligible book must be empty in this model. Fully filled orders reveal only lower bounds. Otter can have 6–26 shares, Lynx 6–19 and Marten 2–3. That gives 1 × 21 × 14 × 2 = 588. There are gaps between feasible changes. A range is a summary of a finite set, with no confidence level or probability weights.

[The solver](../marketlab/bounds.py) filters each book against the observed request, executed tiers and fee. All retained choices give the same baseline debit. Starting with the same cash, that fixes the next baseline request by induction. It checks a full baseline path, then sizes every alternative request afresh for every compatible combination. An observed book fixes that window. Invalid logs and oversized searches fail explicitly. The limits are 1,000 candidate books per missing window and 200,000 paths.

## What to record

**Testable claim.** Could one fixed yes/no field, “at least *k* eligible shares at window *i*”, eliminate every strict reversal for `11/6 → 11/14`? Test all 11 + 26 + 19 + 3 = 59 fields. Reject a field if a single log with the same field value permits both a negative and a positive change. Zero versus a gain alone is not a strict reversal.

```sh
python3 -m marketlab.recording
python3 -m unittest discover -s tests -p audit_recording.py -v
```

Each command runs the complete enumeration. The second also [checks each path](../tests/audit_recording.py) against a separate integer-cent calculation and compares the aggregates with the tables below. The [study](../marketlab/recording.py) groups worlds by the **original log**, then subdivides each group by the extra evidence. Count an original log once if any subgroup still contains a reversal. The widest range measures uncertainty in the amount, a separate question.

| Arrival model | Worlds | Different logs | Logs fixing an exact change | Logs permitting both signs |
| --- | ---: | ---: | ---: | ---: |
| Cheapest prefix | 25,920 | 1,157 | 832 | 3 |
| Separate tiers | 172,800 | 4,045 | 2,757 | 89 |

Only Otter has two eligible prices. The first model allows 27 prefixes there. The second allows 10 × 18 combinations of quantities at 0.68 and 0.82. The observed four-trial example above is one log, not a random draw from either model.

| Extra arrival data | Conflicting logs, prefix | Conflicting logs, separate tiers | Widest range, separate tiers |
| --- | ---: | ---: | ---: |
| Log alone | 3 | 89 | 1.38 |
| Heron book | 0 | 82 | 1.38 |
| Otter book | 3 | 8 | 1.25 |
| Lynx book | 3 | 89 | 1.38 |
| Marten book | 3 | 89 | 1.38 |
| All four sizes | 0 | 18 | 0.62 |
| Heron + Otter books | 0 | 0 | 1.20 |
| All four books | 0 | 0 | 0.00 |

**No single threshold works.** The best prefix flags (Heron ≥ 8 or ≥ 9) leave 2 conflicts. With separate tiers, even the best (Otter ≥ 8) leaves 54. Recording Heron and Otter books eliminates opposite signs here but can still leave a range of 1.20. No single snapshot always recovers the amount. Counts across models have different denominators.

**A sufficient logging rule.** Save the cheapest 12 eligible shares with their prices at every arrival, or the complete eligible book if shorter. Both policies reserve 0.90 and can spend at most 11, so neither can ever request a thirteenth share. Knowing each fill fixes the next budget. Eleven shares are insufficient for a uniform cutoff. With only Otter available, 11 versus 12 surviving shares have identical first eleven prices and identical original fills. The higher-cap net is 3.02 versus 3.18. This bound depends on the caps, reservation and execution model.

## Why keep a zero request?

A second test uses three fresh batches, A at 0.84 × 7, A at 0.88 × 5 and B at 0.86 × 10. The original rule requests 6 / 0 / 6 and nets 1.56. Only the middle arrival is missing. Under the higher cap, each additional A in that batch displaces a more profitable B.

| Middle A available | 0 | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Change in net | +0.02 | 0.00 | −0.02 | −0.04 | −0.06 | −0.08 |

An observed empty book (`()`) gives +0.02. A missing book (`None`) leaves all six possibilities. Dropping this candidate silently selects the first answer. A reversal is not inevitable. In the original four trials, fixing all positive-fill books and varying the unrequested Marten for `11/14 → 28/14` leaves +3.08 to +3.47.

## An external check

Do these two arrival models even contain the price vectors seen later in an archive? The [Lucyd testnet study](clock.md) and [external Parquet protocol](archive.md) test that question one order at a time. They keep fractional displayed quantities. They do not replay the museum wallet or assign profits to archived quotes.

## Limits

These are counterexamples and exact results for specified finite models. We fix the candidate list before comparing rules. No hidden arrival can add offers or change prices. Larger orders do not influence later batches. All fills are simulated, contracts have no settlement disputes and there is no queue. A real feed can violate every one of these assumptions. A fill log cannot recover unrecorded candidates, and a last pre-send book cannot certify executable depth at arrival.
