# Can a forecast score better while underestimating every election?

In the 2008 Czech Senate runoffs, **23 of 26** first-round leaders won. A model using the size of each lead gave them an average chance of **59.8%**. The observed win rate was **88.5%**. The model also lost to a simple forecast that gave everyone the same probability.

In 2010 the model gave first-round leaders an average of **61.3%**. They won **77.8%** of the runoffs. The simple forecast of 66.8% was closer to the average. Yet this time the lead model scored better, because it assigned higher probabilities to enough of the eventual winners.

![The average forecast fell short in all eleven elections. Brier loss fell in seven and rose in 2008, 2012, 2016 and 2022.](czech.svg)

[Source, exclusions and licence](../research/data/README.md#czech-senate-runoffs) · [Anonymous inputs](../research/data/czech.csv) · [Replay](../research/czech.py) · [Tests](../tests/test_czech.py)

Run from the repository root with Python 3.10+ and the standard library.

```sh
python3 -m research.czech
python3 -m research.czech --svg | cmp - docs/czech.svg
```

## The comparison

The question is whether the first-round leader wins the runoff against the same opponent. Use all valid votes to check for an outright majority. Only then measure the leader’s share **among the top two**.

For example, suppose the top two took 45 and 35 votes out of 100. The leader has 45/80, or 56.25%, of their combined votes. In an earlier race, suppose a leader fell from 60% of the top two to 53% in the runoff. Applying that seven-point fall to 56.25% gives 49.25%. This earlier race contributes a zero to the new forecast, even though its own leader won.

Repeat for every earlier race. Count a share above half as one, exactly half as half, and below half as zero. Average within each election. With **k** earlier elections, the lead forecast **q** is one plus the sum of those averages, divided by **k + 2**. The baseline **h** uses the same smoothing on the fraction of leaders who actually won each earlier election.

The first four elections, 1996–2002, supply the initial history. Compute all forecasts in an election before adding its outcomes to the history. The next 11 elections produced 284 forecasts. A court voided one contest, leaving 283 for scoring. Every election gets equal weight.

| 2004–2024 | Lead model q | Historical rate h |
| --- | ---: | ---: |
| Mean forecast | 65.35% | 68.24% |
| Mean absolute gap from the election win rate | 14.50 pp | 12.25 pp |
| Brier loss per runoff, averaged by election | **0.15959** | 0.17626 |

The average observed rate was 79.85%. Brier loss is the mean squared error of the probabilities against individual 0/1 results. Lower is better. Always predicting a win scored 0.20153. Assigning everyone one half scored 0.25000.

## Where the gain came from

Let **m** be the mean forecast in an election and **w** the observed win rate. The change in Brier loss has two parts. Use the same scored races for both parts, with population variances and covariances.

| Component | Calculation in each election | Mean change |
| --- | --- | ---: |
| Error in the election mean | (m − w)² − (h − w)² | +0.007081 |
| Variation across races | Var(q) − 2 Cov(q, win) | −0.023743 |
| Total | Brier(q) − Brier(h) | **−0.016662** |

The spread in forecasts costs Var(q). It earns that cost back when higher probabilities line up with more wins. In 2010 the error in the mean cost 0.01519, while variation across races saved 0.03696. In 2018 the mechanism reversed. A closer mean saved 0.00572, but variation across races cost 0.00417. The lead model beat the baseline in both years.

## Could four uncertain records erase the gain?

One 1998 district lacked a station in each round. Three 2006 results differed across two official publications. The main calculation skips the incomplete district and uses the XML for the three discrepancies. [The checks on the two publications](../research/data/README.md#czech-senate-runoffs) explain why.

| Recalculate the entire history | Change in Brier loss |
| --- | ---: |
| Use the partial 1998 totals | −0.016158 |
| Remove the three disputed races | −0.017068 |
| Remove the whole 2006 election | −0.014983 |
| Remove any one election and refit | −0.019537 to −0.011142 |

Removing a training election also postpones the first test until four earlier elections remain.

For a stronger check, allow each of the four races to be absent or to have any valid shares and either winner. The code gives the lead model a deliberately difficult test.

1. For every earlier election with gaps, put every missing comparison at zero when scoring a winner and at one when scoring a loser. These are the endpoints even if some records are absent, since adding zeros can only lower a mean and adding ones can only raise it.
2. For gaps in the election being scored, try every possible number of extra races and wins. Bound each extra winner’s probability from below using a lead of one half. Bound each extra loser’s from above using a share of one. The forecast increases or stays flat as the lead rises.
3. Give the baseline the best common probability in its possible range, as close as possible to that election’s actual win rate. This uses outcomes to bound the loss, never to form a forecast.

Those choices can contradict each other. That makes the bound conservative. **Even this upper bound is negative**, at −0.007418 across all tests, −0.001217 in 2004–2012 and −0.012587 in 2014–2024. Dropping any one election’s score while leaving its training contribution intact still gives an upper bound below zero. This check covers only the specified gaps. It gives no confidence level.

[How do the same forecasts perform when a false win call costs three times as much as a missed win?](czech-decisions.md)

[Can two histories with the same printed percentages and winners give opposite score rankings?](precision.md)

[Can identical district probabilities give different forecasts for the number of winners?](counts.md)

[If every leader has the same chance, is every winning list equally likely?](exchangeability.md)

[What can a win probability tell us about the margin?](share-shape.md)

## What the archive cannot tell us

The XML files were generated in September 2026 and contain both rounds. Forecasts use only the current first-round lead and earlier elections. The archive cannot prove which version was available before each runoff. The decomposition and four-record stress test followed inspection of the historical errors. This is a retrospective scoring comparison with eleven test dates. It includes no market prices or evidence of a tradable return.

Statistical data © Český statistický úřad (ČSÚ) 2026. [Adaptation and CC BY 4.0 attribution](../research/data/README.md#czech-senate-runoffs).
