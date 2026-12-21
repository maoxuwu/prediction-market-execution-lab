# How many decimal places preserve the forecast comparison?

Suppose an election bulletin reports only whole percentages. Two versions of the same 283 Czech Senate runoffs can agree on **every printed share and every winner** and still disagree about which forecast scored better. Retaining one decimal place settles that comparison, even though 247 of the 283 individual forecasts remain uncertain.

![The whole-percentage loss range crosses zero. Two histories with identical reports give changes of −0.01666 and +0.00133. With a tenth of a percentage point the upper bound is −0.01313.](precision.svg)

[Original comparison](czech.md) · [Input and licence](../research/data/README.md#czech-senate-runoffs) · [Replay](../research/precision.py) · [Tests](../tests/test_precision.py)

[What if we also know the order of districts that printed the same percentage?](ranks.md)

## A small example

An earlier leader took 60% of the top two votes in round one and 55% in the runoff. The [lead model](czech.md#the-comparison) applies that five-point fall to the current leader. If the current share is 55%, the result lands exactly at 50%, worth half a win in the calculation.

Keep the first and current shares fixed. A previous runoff share of 54.6% makes the new comparison a loss. A share of 55.4% makes it a win. Both round to 55% and both describe a past winner. The **historical win rate** is unchanged.

## Two ways to check the comparison

Use the same 15 elections from 1996 through 2024. Keep the [source exclusions and disputed results](czech.md#could-four-uncertain-records-erase-the-gain) fixed. Take the first four elections as history. Freeze all forecasts for each later election before adding its results. Of 284 forecasts, one was later voided. Average squared errors within each of the 11 test elections, then weight elections equally. A negative change favours the lead model.

| What the reader sees | Forecasts with one possible value | Lower bound on change | Upper bound on change |
| --- | ---: | ---: | ---: |
| Whole percentages | 13 / 283 | −0.046260 | +0.017867 |
| Tenths of a percentage point | 36 / 283 | −0.020019 | **−0.013131** |

**Bound every forecast.** A larger lead in the current race raises the forecast or leaves it unchanged. A higher first-round share in a past race lowers it or leaves it unchanged. A higher runoff share in that same race has the opposite effect. These directions give the smallest and largest possible forecast for each row. Once the winner is known, take whichever end gives the worse squared error. A single historical race may need conflicting values to hurt two different forecasts. That makes the upper bound conservative. A negative upper bound still settles the comparison.

**Build one alternative history.** With whole percentages the bounds straddle zero. To prove that the ranking can actually reverse, the code constructs one set of shares for all the elections. Each historical race retains the same two shares every time the model uses it. The code checks the printed shares, years, source flags and winners, then replays the ordinary forecasting rule from scratch.

| Complete history | 2004–2012 | 2014–2024 | All 11 elections |
| --- | ---: | ---: | ---: |
| Archived comparison | −0.016585 | −0.016727 | −0.016662 |
| Alternative with identical whole percentages | +0.001926 | +0.000840 | **+0.001334** |

The search uses the observed outcomes to construct a counterexample. It tries shares on a grid spaced a quarter of a percentage point apart, working backwards through the elections three times. It accepts a change only if the overall score difference increases, including the effects on later forecasts. One example proves the reversal is possible. It gives no estimate of its frequency or of the largest possible reversal.

## Reproduce the numbers

Run with Python 3.10+ and the standard library from the repository root.

```sh
python3 -m research.precision
python3 -m research.precision --svg | cmp - docs/precision.svg
python3 -m unittest discover -s tests -p 'test_precision.py'
```

The [public table](../research/data/czech.csv) stores the first-round leader’s share **x** of the two finalists’ combined vote and a cutoff **t**. Recover the runoff share as **y = 1/2 + x − t**. The stored x and t are rounded to six decimal places. Allow an error of 0.0000005 in x and 0.000001 in the reconstructed y. All whole percentages are unambiguous. At one decimal place a 2006 runoff share and a 2018 first-round share each admit two reports. The bounds cover all four combinations.

A number halfway between two displayed values rounds up. A printed 55% therefore covers [54.5%, 55.5%). The first-round leader must have more than half and less than all of the two-person vote. The runoff winner must be on the correct side of half, even when the report reads 50%.

For the bounds, divide a reporting step into eight ticks. All cell boundaries are multiples of four ticks. Move an excluded boundary one tick inward. The comparison uses only three shares, so even three such moves cannot reverse a strict gap of at least four ticks. If the limiting comparison is a tie, the movement is inward in the same direction for all three terms at that extreme. An attainable tie still gets half credit. This finite grid suffices for the individual endpoints.

The experiment assumes only the rounded shares, outcomes, eligibility and source flags survive. It does not fix vote counts, the exact ordering of districts inside a printed value or the standings of other candidates. The alternative is a mathematical example. The historical reconstruction supplies no evidence about the precision of a bulletin available before voting, market prices or executable returns.

Statistical data © Český statistický úřad (ČSÚ) 2026. The chart and calculations adapt the [anonymous input](../research/data/README.md#czech-senate-runoffs) by rounding the shares again, varying them within each cell and recomputing the scores. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No endorsement is implied.
