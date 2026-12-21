# Would a little weight on the last election margin help?

In [Richmond Park’s 2015 general election](https://electionresults.parliament.uk/elections/467), the Conservatives won by 38.94 percentage points. A forecast based on past by-election results gave the party an **81.75%** chance of holding the seat in December 2016. Giving more weight to seats with similar margins raised that to **88.40%**.

The [official list of eight candidates](https://www.kingston.gov.uk/ward-elections/2016-december-richmond-park-election-results) had no Conservative candidate.

How much of the margin forecast’s poor performance came from missing that fact? And could a smaller adjustment have helped?

```sh
python3 -m research.retention --weight .25
python3 -m research.retention --daily
```

The commands run offline. [Data and sources](../research/data/README.md#uk-by-elections) · [Forecasts](../research/retention.py) · [Tests](../tests/test_retention.py)

## Give both forecasts the same information

The target is whether the party that won at the opening general election wins the by-election. An independent stands under a different label even if they previously represented the party.

Start with 20 by-elections on 15 dates in the 2010–15 Parliament. Make forecasts for the next **38 seats on 30 dates**, through the end of the 2019–24 Parliament. Each day counts once. On a day with several seats, average the seats’ squared probability errors first. This is the Brier loss. A perfect forecast scores zero. Reporting 50% every time scores 0.25.

| How the forecasts handle Richmond Park | Baseline | Margin forecast | Extra loss at 25% weight | Extra loss at 100% |
| --- | ---: | ---: | ---: | ---: |
| Original forecasts | 0.260105 | 0.265586 | +0.001099 | +0.005481 |
| Zero on that date only | 0.237830 | 0.239535 | +0.000183 | +0.001705 |
| Zero and refit | 0.245278 | 0.248454 | +0.000303 | +0.003176 |

In the second row both forecasts give Richmond Park zero and keep its outcome in the history of later dates. In the third, both also exclude that seat from subsequent training. The party appears on the recorded ballot in each of the other 57 eligible elections, including training.

Both original forecasts favoured the party that won the general election in all 38 contests. Those parties held 21 seats. Both forecasts did worse than a constant 50%. Fixing a single impossible prediction took both below 0.25. Within each row the forecast based on the margin still lost to the simpler baseline.

![Extra loss rises from zero for every positive weight. The largest penalty is 0.005481 with the original forecasts.](retention.svg)

## Why the curve settles every fixed weight

Call the baseline probability *b*, the margin forecast *p* and the outcome *y*. Give the margin forecast a fixed share *w* between zero and one. The blended forecast is *b + w(p − b)*. Expand the square to get the change in average loss.

```text
change(w) = L w + Q w²
        L = average of 2 (b − y) (p − b)
        Q = average of (p − b)²
```

Use the same daily weights for both averages. In the original forecasts, **L = 0.00403639** and **Q = 0.00144452**. The first term measures whether the adjustment tends to correct the baseline’s errors. Here it pushes the wrong way on average. The second term is always nonnegative.

The initial slope *L* stays positive in both checks, at 0.00040824 and 0.00055955. **Every fixed positive weight raises full-period loss in all three rows.** This covers even arbitrarily small weights. The calculation says nothing about a weight chosen separately for each poll using new information.

## One day changes the answer after the roster check

Drop each date from the score in turn. Keep all forecasts fixed, including later ones. With the original forecasts, the smallest remaining slope is +0.000422. With zero on the Richmond Park date, **7 of 30** omissions give a negative slope. After refitting, **10 of 30** do. A negative slope means a small enough positive weight helps.

Only one omission gives the full margin forecast a lower loss in either roster check. In [North Shropshire on 16 December 2021](https://electionresults.parliament.uk/elections/3906), the incumbent party lost. The margin raised its forecast from 74.75% to 78.91% in the second row. Without that day’s score the second row’s loss difference falls to −0.000442 and the third’s to −0.001543.

## Reconstruct the two probabilities

Use earlier by-elections held **more than 14 days** before each target date. Score all seats on the same date before adding any of them to history. Require at least eight historical dates. Define *m* as the general election winner’s lead over the runner-up divided by valid votes.

For a target margin *m* and a historical margin *mᵢ*, set *kᵢ = 1 / (1 + ((m − mᵢ) / 0.10)²)*. A ten percentage point difference halves the weight. For each historical date, average the indicators of a hold, the weights and their products across seats. Sum those daily averages over the *n* eligible dates.

```text
baseline = (1 + sum of daily averages of y) / (n + 2)
margin   = (1 + n × sum of daily averages of k y
                  / sum of daily averages of k) / (n + 2)
```

The two probabilities have the same smoothing. Equal weights give identical forecasts.

[What if the results arrived late?](report-dates.md) At a 90-day delay cap, every positive fixed weight still raises loss on the original 30 dates.

[What if matching also changes the amount of smoothing?](shrinkage.md) The score can improve even when matching itself makes it worse.

This is a retrospective comparison. The original forecast rule came first. The blend and roster checks followed inspection of the errors. The [Parliament results service](https://electionresults.parliament.uk/meta/verification) can revise records. The 14-day gap is an assumption. The declarations do not establish when the same information was available before each poll. These scores cannot establish an executable price or a trading return.

Contains Parliamentary information licensed under the [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).
