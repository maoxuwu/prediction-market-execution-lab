# Did a stronger parliamentary majority improve the forecast?

On 3 March 2024, Swiss voters considered two pension proposals. Parliament recommended rejecting both. A model that also counted how strongly the two chambers opposed them gave each proposal **a 6.69% chance of passing**. One passed and one failed.

Across 42 voting days, adding support bands to parliament’s recommendation lowered the average Brier loss by **0.000071**. Repeating the update with the same observations and ignoring the bands did better. It lowered the loss by **0.000145**.

```sh
python3 -m research.swiss
python3 -m research.swiss --daily
```

These commands work offline. [Data and rebuild](../research/data/README.md#swiss-federal-votes) · [Scoring code](../research/swiss.py) · [Tests](../tests/test_swiss.py)

[How many proposals passed, and which ones?](winners.md)

## How much did one Sunday matter?

![Ten of 42 leave-one-date-out estimates favour advice alone. Dropping February 2022 makes the biggest difference.](swiss.svg)

Each point drops one voting day from the **score**. The forecasts stay fixed, including those made later. The highlighted dates explain why the average difference can be misleading.

- **13 February 2022.** Parliament recommended rejecting a proposal to limit tobacco advertising. Its support among the two chambers averaged 39.56%. The middle band raised the estimate from 8.53% to 15.78%. The proposal [passed](https://ekkj.admin.ch/publikationen/3-minuten-fuer-die-jungen/artikel/kinder-und-jugendliche-umfassend-vor-tabakwerbung-schuetzen). Dropping that day’s four proposals makes the band model **worse by 0.001016**.
- **3 March 2024.** The two pension proposals fell in the same low band. Voters approved an [additional annual pension payment](https://www.bsv.admin.ch/de/volksinitiative-fuer-ein-besseres-leben-im-alter-initiative-fuer-eine-13-ahv-rente) and rejected a [retirement age change](https://www.bsv.admin.ch/de/renteninitiative-ahv-2024). Both estimates fell from 8.97% to 6.69%. That hurt more on the first proposal than it helped on the second. Dropping the day makes the band model **better by 0.000542**.

These examples were chosen after scoring. The [2022 booklet](https://www.bk.admin.ch/dam/de/sd-web/JwKnnvQMcYT2/2022-02-13_erlaeuterungen_des_bundesrates.pdf#page=5) and [2024 booklet](https://www.bk.admin.ch/dam/de/sd-web/In9i5Kp4p64r/2024-03-03_erlaeuterungen_des_bundesrates.pdf#page=5) agree with the vote counts used for both chambers on all six proposals.

## The original test

The initial sample contains 208 proposals on 73 dates from 1980 through 2009. Each forecast uses only voting days more than seven days earlier. Both chambers’ final votes must also predate that cutoff. Proposals voted on together cannot train one another. Each loss is the squared difference between a probability and a binary outcome. Average the individual losses within a day, then give every day equal weight.

| Test period | Days | Proposals | Legal form | Add advice | Add band | Band − advice |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2010–2017 | 19 | 48 | 0.095816 | 0.090505 | 0.091988 | +0.001483 |
| 2018–2025 | 23 | 63 | 0.151253 | 0.152274 | 0.150919 | −0.001355 |
| All dates | 42 | 111 | 0.126174 | 0.124331 | 0.124259 | −0.000071 |

The test required improvement over both simpler models in both periods and overall, including after removing any one day or year from the overall score. **It failed.** The band model beat advice on 19 of 42 days. Dropping 2015, 2021, 2022 or 2024 alone also reverses the comparison. Changing the weight of the parent forecast from eight to four makes the band model worse by 0.000745. Raising it to sixteen makes it better by 0.000471.

All these forecasts are retrospective estimates using a later compilation. Earlier research had already covered aggregate initiative results. The publication times of the historical data versions remain unverified. This study does not compare these probabilities with market quotes or establish a trading return.

## What changes between the models?

For each group, give a historical voting day one observation equal to the fraction of its proposals in that group that passed. Call the sum of these observations *s* and the number of days *n*. Recalculate both when the group changes.

1. **Form.** Separate mandatory referendums, optional referendums and drafted popular initiatives. The estimate is `(1 + s) / (2 + n)`.
2. **Advice.** Within a form, keep the same parliamentary recommendation. Update to `(8 × form estimate + s) / (8 + n)`. In the test period, every valid recommendation supported the two referendum types and opposed the initiatives. That leaves little scope to separate the effect of advice from a second use of the same history.
3. **Band.** Divide each chamber’s yes votes by its yes and no votes combined, then average the two shares. Below one third is low, above two thirds is high, and both cut points belong to the middle. Within the same form and advice, keep just that band. Update to `(8 × advice estimate + s) / (8 + n)`. The advice and band models fall back to the form estimate on two proposals without usable advice.

The two missing recommendations show why the denominator matters. On 17 June 2012 and 3 March 2013, one of three proposals had no usable advice. Its two forecasts were identical. Leaving it out of **scoring only** raises the weight of each remaining proposal from 1/3 to 1/2 on those dates. With the same training history, the overall difference flips from −0.000071 to **+0.000009**.

The target is **legal adoption**. In this sample, mandatory referendums and drafted initiatives need both a popular majority and a majority of cantonal votes. Optional referendums need only the popular majority. In [2013](https://www.bsv.admin.ch/de/verfassungsartikel-ueber-die-familienpolitik-eidgenoessische-volksabstimmung-vom-3-maerz-2013) and [2020](https://www.ejpd.admin.ch/de/verantwortungsvolle-unternehmen), a popular majority backed a proposal that failed the cantonal requirement. Changing only these two test labels makes the loss reduction look almost 17 times larger.

## The extra update needs a control

The next two controls were added after scoring. Imagine that the history contains just one vote and it passed. All three groups contain exactly that vote. The three forecasts are 2/3, 19/27 and 179/243. The third forecast rises from 70.4% to 73.7% even though the last split contributes no new evidence.

| Third update | Mean Brier loss |
| --- | ---: |
| Keep the advice forecast unchanged | 0.124331 |
| Repeat the advice update with the same history | 0.124186 |
| Use the advice group’s pass rate with the band’s sample size | 0.124179 |
| Use the band’s own pass rate and sample size | 0.124259 |

The third row still needs band membership to find the sample size. Comparing the last two rows holds that weight fixed. Substituting the band’s own historical pass rate **raises** loss by 0.000080. These controls explain this particular comparison. They would need fresh dates to qualify as a new forecasting test.

[Back to the execution lab](../README.md) · [How a vote report changed a simulated order](runoff.md)
