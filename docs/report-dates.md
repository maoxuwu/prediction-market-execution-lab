# A result cannot disappear from a forecast history

A backtest lets the forecaster use the **16 June 2016** by-election result for the October poll, then hides it for the December poll. If a report stays available once it arrives, that history is impossible.

It changes which forecast wins. On the first 12 UK test dates, choosing the most favourable history separately at each date makes the election-margin forecast look better by 0.000450 in average Brier loss. With one release date per report, even the most favourable calendar leaves it **worse by 0.001246**.

These are extreme cases constructed after seeing the outcomes. They show how much conclusions depend on timing assumptions. The actual release dates remain unknown.

```sh
python3 -m research.report_dates
python3 -m research.report_dates --trace
python3 -m research.report_dates --svg
```

[Data and provenance](../research/data/README.md#uk-by-elections) · [Original comparison](retention.md) · [Offline calculation](../research/report_dates.py) · [Tests](../tests/test_report_dates.py)

## What a delay can change

Take the [same 58 seats on 45 dates](../research/data/retention.csv). Start with the 15 dates in the 2010–15 Parliament. Test on 38 seats across the next 30 dates. The outcome is whether the party that won the opening general election holds the seat. Keep the original rules for both forecasts, including the non-entry discussed in [the earlier study](retention.md).

The baseline uses the historical hold rate. The alternative puts more weight on previous seats with similar opening margins. Both use the same available dates and smoothing. Average squared probability errors within a poll date, then give each date equal weight. Below, **negative** means the margin forecast has lower loss.

| Dates | Immediate reports | Delays up to 90 days | Delays up to 365 days | Separate daily minima at 365 days |
| --- | ---: | ---: | ---: | ---: |
| First 12 | +0.005429 | +0.003511 to +0.006848 | +0.001246 to +0.008623 | −0.000450 |
| Last 18 | +0.005516 | +0.001532 to +0.006908 | −0.003624 to +0.012078 | −0.008640 |
| All 30 | +0.005481 | +0.002324 to +0.006884 | −0.001676 to +0.010696 | −0.005364 |

Each range allows every report its own delay. Both endpoints have a compatible calendar for that period. The last column relaxes the requirement that earlier reports stay visible. On the first 12 dates, all the daily minima are unique and jointly require seven disappearances across five pairs of dates. The first involves forecasts for 20 October and 8 December 2016.

## Does using a smaller weight help?

![For a small positive weight both methods first allow improvement at 119 days. At 25% the separate and consistent thresholds are 119 and 182 days. At full weight they are 189 and 210 days.](report-dates.svg)

Let *w* be one fixed weight on the margin forecast. The change in Brier loss on any one calendar is [w(L + wQ)](retention.md#why-the-curve-settles-every-fixed-weight), where *Q* is an average of squares. At a 90-day cap the smallest *L* across all 1,492,992 distinct visible histories is **+0.000919537**. Since *Q* is nonnegative, every positive weight raises full-period loss for every allowed calendar.

The chart shows when at least one favourable calendar first exists. For a sufficiently small positive weight, look for a negative slope *L*. At weight zero the two forecasts are identical. The program prints *L + wQ*, so multiply by *w* to recover the loss difference for any positive weight.

At 25% the minimum loss difference moves from +0.000000747 at 181 days to −0.000161 at 182. At full weight it moves from +0.000011 at 209 days to −0.000572 at 210. The no-delay history remains possible in all these cases. A sign change in the lower bound alone cannot establish an advantage.

## How to reproduce a feasible history

One report covers all seats voting on the same day. Its arrival is an integer date between polling day and the delay cap, inclusive. It must arrive **strictly before** the target poll minus 14 days. One 210-day example holds the report from 6 May 2021 until 2 December 2021. That is exactly the cutoff for 16 December, so the forecaster cannot use it yet.

1. List all locally possible report sets at each cutoff. Even under a 365-day cap, at most seven reports are uncertain at once.
2. Link two consecutive sets only if the earlier set is contained in the later one. This is sufficient here. Each report can arrive at the later of its poll and the last cutoff at which it was absent. The local constraints keep that date inside its window.
3. For each set, keep the lowest and highest cumulative loss changes and the number of paths leading there. Future forecasts depend only on the reports available then. The 365-day calculation visits 585 date-and-set combinations in place of 113,773,156,761,600,000 complete visible histories.
4. Check counts separately by multiplying the numbers of possible first visible decisions. Reconstruct both extreme calendars and replay the strict cutoff. Use a binary search over integer delay caps, since a larger cap always permits the smaller cap’s histories.

The code uses rational arithmetic on the published 15-decimal margins. It rounds each daily coefficient down in units of 10⁻²⁴. The error in each endpoint of *L + wQ* is below 2 × 10⁻²⁴. The sign search stops if rounding could change the answer. The tests also compare the forecasts with the earlier implementation and enumerate all release dates in a small example.

The comparison holds opening margins and recorded outcomes fixed. It cannot establish what a forecaster knew at the time, whether a contract was offered or whether any trade was possible.

Contains Parliamentary information licensed under the [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/). No endorsement is implied.
