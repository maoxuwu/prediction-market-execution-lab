# Should a revised probability ever reach 100%?

In a replay of Czech Senate runoffs, one rule assigned certainty to eleven first-round leaders. Ten won and a court voided the other contest. The rule narrowly beat a version that always left room for a loss.

**The ranking depends on what happens after a result changes.** Across 438 hypothetical changes, correcting only the score would reverse the ranking 26 times. Rebuilding every subsequent forecast would reverse it 32 times. Seven reversals appear only after refitting, and one disappears.

![Ranges of Brier loss differences for changes to scoring, training or both. Updating training alone produces zero reversals.](caps.svg)

## One result has two effects

Take the 22nd row of 2004 in the [anonymous table](../research/data/czech.csv), counting from one within the year. The two rules gave the leader probabilities of 88.27% and 83.33%. The leader won. What if that leader had finished the runoff just as far **below** half as they actually finished above it?

| Brier loss of the rule capped at 1 minus that of the smoothed rule | Difference |
| --- | ---: |
| Original record | −0.000422353 |
| Rescore the 2004 contest only | −0.000077194 |
| Update later training only | −0.000298478 |
| Rescore and update later training | **+0.000046681** |

Each change on its own leaves the original winner ahead. Together they put the smoothed rule ahead. The 27th row of 2006 goes the other way. Updating only the score gives +0.000002302. Including later forecasts gives −0.000012515.

The arithmetic works because forecasts use only earlier elections. The changed result cannot affect its own forecast. It can affect the losses of many forecasts issued later. For every case, the difference after both changes equals the two intermediate differences added together, less the original difference. Counts of reversals do not obey that identity.

## Give both rules the same average

The [Czech Senate replay](czech.md) estimates how likely the first-round leader is to win against the same opponent. Its lead forecast **q** uses the size of that lead. The historical rate **h** is the same for everyone in the election. Both use the previous **k** elections with one added success and one added failure.

A simple way to raise the average is to set a floor at h. That gives every leader below h the same estimate. To preserve more of the original differences, set the target average to the mean of max(q, h) and raise each q by the same amount until it reaches a cap. Once some forecasts reach the cap, distribute the remaining increase equally among those with room left. Compute the shift separately for each cap.

* **Cap at 1** allows an estimate of certainty.
* **Smoothed cap** uses (k + 1) / (k + 2), the largest possible value of q or h. It starts at 5/6 and ends at 15/16.

Both rules can attain the target because every floor estimate is at most the smoothed cap. Calculate the average across **all issued forecasts**, including the contest later voided in 2016. Exclude that contest from scoring and subsequent training. The two rules can then have different means on the scored subset.

| 2004–2024, lower is better | Brier loss | Negative log loss |
| --- | ---: | ---: |
| Lead forecast | 0.159595 | 0.486131 |
| Floor | 0.151047 | 0.468846 |
| Cap at 1 | **0.142182** | **0.432074** |
| Smoothed cap | 0.142604 | 0.442477 |

The Brier loss is the squared error against zero or one. Log loss is the negative natural logarithm of the probability assigned to the observed outcome. A single defeat at a forecast of 1 gives infinite log loss. Ten of the hypothetical histories produce that outcome. The smoothed forecasts stay strictly inside (0, 1).

## What changed in the replay?

Hold the first-round share x fixed and replace one final two-person share y by 1 − y. In the table this moves the stored threshold g = x + ½ − y to 2x − g. All other outcomes, race eligibility and dates stay fixed. Each scenario starts again from the original table.

The first four elections contain 155 usable training records. The next eleven contain 283 scored contests. Each election receives equal weight, and each valid contest within it receives equal weight. The 155 early changes can only affect later training. Among the 283 scored cases alone, the same 26 and 32 reversals occur. The counts measure sensitivity to a chosen change. They give no estimate of a recording error rate.

The main replay keeps the [original source decisions](../research/data/README.md#czech-senate-runoffs). Using the incomplete 1998 totals produces a Brier difference of −0.000453094. Dropping three disputed 2006 records instead gives −0.000410635. These two checks leave the sign unchanged.

The inputs have six decimal places. Only one reflected threshold lies within 0.000002 of a later test lead, the maximum rounding uncertainty of that comparison. A 2014 change produces an exact tie with a 2018 lead. The standard rule counts half a success. Perturbing the threshold to either side keeps the original ranking.

These alternatives were designed after looking at the historical replay. The example tests how a ranking depends on the training history. It establishes neither prospective forecast quality nor a trading return.

## Reproduce the comparison

Run from the repository root with Python 3.10 or later and the standard library.

```sh
python3 -m research.caps
python3 -m research.caps --svg | cmp - docs/caps.svg
python3 -m unittest discover -s tests -p 'test_caps.py'
```

[Replay](../research/caps.py) · [Figure](../research/caps_chart.py) · [Tests](../tests/test_caps.py)

Statistical data © Český statistický úřad (ČSÚ) 2026. [Adaptation and CC BY 4.0 attribution](../research/data/README.md#czech-senate-runoffs).
