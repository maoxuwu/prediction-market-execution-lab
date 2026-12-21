# Can a win probability tell you the chance of winning by 20 points?

Four forecasts give the leader a **5/6 chance of winning**. They put the chance of winning by *more than* 20 percentage points anywhere from **5.27% to 76.25%**. In a two-person runoff that second question asks whether the leader gets strictly more than 60% of the vote.

This is a constructed example. The [historical replay](#what-changed-in-the-czech-replay) tests a related question. If each forecasting method keeps its win probability, mean share and variance, can the method that scores better on the full distribution still change?

[Run the model](../research/share_shape.py) · [Independent checks](../tests/test_share_shape.py) · [Input and licence](../research/data/README.md#czech-senate-runoffs)

## One fictional race

Suppose the leader in each of four earlier races took 70% of the top two votes in round one and 35% in the runoff. Today's leader has 90% of the top two votes.

* **Shift.** Apply the previous 35 percentage point fall. The resulting share is 55%.
* **Odds.** Multiply today's vote ratio of 9 to 1 by the historical change in vote ratio, (35/65) ÷ (70/30). The resulting share is 67.5%.

Each earlier race supplies one draw. Give two further draws to a background distribution, called the prior. Of six units of probability weight, four therefore go to the model's share and two to the prior. Both priors below put exactly half their weight above 50%. The chance of winning is (4 + 1)/6 in all four cases.

| Method | Prior | Chance of winning | Chance above 60% | Mean share |
| --- | --- | ---: | ---: | ---: |
| Shift | Peak | 83.33% | 5.27% | 53.33% |
| Shift | Shelf | 83.33% | 9.58% | 53.33% |
| Odds | Peak | 83.33% | 71.93% | 61.67% |
| Odds | Shelf | 83.33% | 76.25% | 61.67% |

Suppose the leader finishes at exactly 60%. Both methods got the winner right. To score the whole distribution, ask whether the leader cleared each possible share threshold from zero to one. Integrate the squared probability error over those thresholds. This gives the continuous ranked probability score (CRPS). Lower is better.

With **Peak**, the odds forecast wins by 37/14080. With **Shelf**, the shift forecast wins by 13/3840. These are exact differences in the constructed example.

## What did the prior swap hold fixed?

Both priors put a quarter of their weight uniformly across the entire range. The other three quarters differ.

| Prior | Where the remaining weight goes |
| --- | --- |
| Peak | Four fifths uniformly from 46% to 54%, one fifth uniformly from 6% to 94% |
| Shelf | Uniformly from 30% to 70% |

Each density is symmetric and never rises as you move away from the centre. A uniform interval of half-width r has variance r²/3. Measured in percentage points, (4 × 4² + 44²)/5 = 20². Both priors therefore have the same variance, 37/1200 in share units, and mean 1/2.

For each method the empirical draws stay fixed. Swapping the prior preserves the first two moments of the **entire forecast**. It also preserves its chance of winning. The two methods can still have different means from each other, as the table shows.

## What changed in the Czech replay?

![In 11 Czech Senate elections the average difference favours odds with Peak and shift with Shelf. Only in 2012 does the lower-scoring method change.](share-shape.svg)

Keep the [original Czech Senate sample](czech.md). Start with four earlier elections. At each of the next 11 elections, apply every earlier change to each current first-round lead, by shift or odds. Clip shifted shares to [0, 1]. Give each earlier election one unit divided equally among its valid races and the prior two units. Issue the whole batch before using any runoff result. One of 284 forecasts was later voided and stayed out of both scoring and subsequent training.

Average scores within elections, then give elections equal weight. A negative difference favours odds. The table shows CRPS for odds minus CRPS for shift in **millionths**.

| Comparison | Peak | Shelf | Conservative rounding radius |
| --- | ---: | ---: | ---: |
| All 11 elections | −34.23 | +33.37 | 6.79 |
| Omit the 2012 score | −32.35 | +35.59 | 6.79 |
| Omit the 2006 score | −73.16 | −9.36 | 6.85 |
| Remove three disputed 2006 races and refit | −50.59 | +15.02 | 6.79 |

Only 2012 changes winner individually. **Even without its score, the average still changes sign.** Every election moved the gap in the same direction when the prior changed. Dropping the 2006 score gives odds the lower average with both priors. The two score omissions leave later training unchanged. The last row removes just the [three disputed observations](../research/data/README.md#czech-senate-runoffs) from both training and scoring.

These are small differences. The shapes were chosen to illustrate sensitivity after the archive had been studied. The same 11 dates provide no new validation that either forecast will transfer or that a margin contract was mispriced.

## Check the calculation

From the repository root with Python 3.10 or newer, run any of the following commands.

```sh
python3 -m research.share_shape --example
python3 -m research.share_shape
python3 -m research.share_shape --drop-disputed
python3 -m research.share_shape --svg
python3 -m unittest discover -s tests -p 'test_share_shape.py'
```

The score integrates a squared straight line between consecutive forecast jumps, density changes and the observed share. A segment of length d with residuals u and v contributes d(u² + uv + v²)/3. The tests independently use mean absolute distances between draws.

The archived first-round share and transfer threshold have six decimal places. Allow each to move by half a unit in the last place. The reconstructed runoff share can then move by a millionth. In the shift rule, the historical first-round share cancels against its appearance in the reconstructed result. For odds, bound each draw by moving the two favourable inputs together and the adverse input the other way. The score change is bounded by twice the average absolute movement of forecast draws plus the movement of the observed share. This follows from the triangle inequality applied to the two absolute-distance terms. Add the two methods' bounds. The calculation also allows six parts in 10¹⁸ for rounding positions on the integration grid. These bounds cover stated precision only. They do not cover revisions, identity errors or when data became available.

Statistical data © Český statistický úřad (ČSÚ) 2026, adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Original sources and transformations](../research/data/README.md#czech-senate-runoffs). No endorsement implied.
