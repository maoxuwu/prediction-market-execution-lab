# Did the turnout update justify paying 34¢?

A [Seoul election contract](https://polymarket.com/event/2026-seoul-mayoral-election-turnout) paid $1 under ordinary resolution if final turnout in the 2026 mayoral race was at least 60% but below 65%. The offer was **34¢ for YES**. A new reading raised one estimate of fair value from **35.38¢ to 37.42¢**, enough to change a decision. Turnout eventually reached 63.58%.

But the older forecast would have bought the same five shares **21 seconds later for 32¢** under the same fill assumption. There are two questions to settle. Was the model precise enough to act, and what would waiting have cost?

[Run the example](../research/seoul.py) · [Sources and rebuild](../research/data/README.md#seoul-turnout) · [Tests](../tests/test_seoul.py) · [Back to the lab](../README.md)

```sh
python3 -m research.seoul
```

## Change one input

At 17:00 on 29 May, the first day of advance voting, 9.93% of eligible voters in Seoul had voted. The replay waits until **19:01 Korea time** using a dated news archive. A trader could have seen the figure much earlier. The archive cannot tell us when the market learned it.

Take each of three previous elections. If turnout at the same hour was `h` and final turnout was `f`, the fraction of remaining voters who went on to vote was `(f − h) / (1 − h)`. Keep that fraction and substitute the current reading `u`. One election gives one scenario.

```text
projected turnout = u + (1 − u) × (f − h) / (1 − h)
```

| Input | From 2014 | From 2018 | From 2022 | Inside the band |
|---|---:|---:|---:|---:|
| Repeat the last reading of 9.02% from 2022 | 60.84% | 60.78% | 53.20% | 2/3 |
| Use 9.93% from 2026 | 61.23% | 61.17% | 53.67% | 2/3 |

Counting hits alone gives exactly the same price. Instead, add the same error width to each scenario. Average the chances that a normal draw around each projection lands in the band. The horizontal axis shows the assumed standard deviation in percentage points.

![At a three-point width, waiting becomes buying YES. At 5.38 both versions wait. At 6.5, buying NO becomes waiting.](seoul.svg)

The NO offer was 74¢. Assume a cost per share of `a + 0.04a(1 − a)` at offer `a`, then require more than 2¢ of expected profit. The model waits when the YES probability is between **23.2304% and 36.8976%**, inclusive.

* From roughly 2.766 to just under 3.073 points, the update moves the decision from waiting to buying YES. At three points it clears the hurdle by **0.53¢**. A 35¢ offer removes the trade. Removing the extra 2¢ hurdle makes both versions buy.
* Above 6.438 through about 6.723 points, the update prevents a NO purchase on price alone. The NO size report was already almost five minutes old.

## Can three points survive the history?

Forecast 2018 using 2014, then 2022 using both earlier elections. Average squared errors across scenarios within each date, weight dates equally and take the square root. Seoul gives **5.38 points**. Both versions wait. Two dates are poor evidence for a particular error distribution.

There is a second check. Some 17:00 readings for the other 16 regions are missing. Give the model every chance to look accurate.

1. Give it zero loss for the whole 2018 election.
2. For 2022, lower every region's reading to 6%. The [reported minimum was 6.31%](https://www.yna.co.kr/view/AKR20220527129900001).
3. Raise each earlier reading to the region's entire two-day advance total. Cap 2018 at 15% because its [reported maximum was 14.57%](https://www.yna.co.kr/view/AKR20180608142300001).
4. A projection rises with the current reading and falls with the earlier one. Any remaining overprediction therefore sets a floor on the error. Give underpredictions zero loss too.

The historical root mean squared error is still **at least 5.02 points**, or **4.22** after dropping the most influential region. Using these historical errors as the width rules out the extra YES purchase. Seoul could behave differently. This bound says nothing about the true probability on election day.

## What could five shares earn?

The May quote was 11.407 seconds old. The last size update supporting five YES shares was 28.040 seconds old. One second later the same offer still passed a 30-second check on that side. Five seconds later a newer quote still showed 34¢, but the size was 33.040 seconds old.

Requiring reconstructed depth and recent size on both sides leaves **no order**. Relax that rule to the purchased side and assume five shares filled after one second. The outcome would have been +$3.25512, with −$1.74488 at risk. There is no record of a fill in this replay.

## Give waiting the same chance

After seeing a lower offer half a minute later, I extended the comparison to the next scheduled check at 19:05. Both versions check every second until 19:05, exclusive, and can attempt one purchase each. They stop after the first attempt even if it fails. Keep the three-point width and the more permissive size check.

| Forecast | First attempt | Offer one second later | Five-share cost | If YES wins | If NO wins |
|---|---|---:|---:|---:|---:|
| With the update | 19:01:00 | 34¢ | $1.74488 | +$3.25512 | −$1.74488 |
| With the old reading | 19:01:21 | 32¢ | $1.64352 | +$3.35648 | −$1.64352 |

At 19:01:20 the offer was 33¢, just above the old model's limit after costs and buffer. One second later 32¢ cleared it. If both orders filled, acting early cost **$0.10136 more under either outcome**. Neither arrival had a new size update since its decision. Require one and both purchases disappear.

At widths from about 3.084 to just under 3.382 points only the updated model would buy over the full four minutes. That would have helped this time, but even this wider range is below the regional error floor. These paths share the same observed quotes and assume no price impact.

**Could a trader know to wait?** At 19:01:00 the later 32¢ offer was unknown. Suppose the 34¢ purchase is certain, waiting either gets all five shares at 32¢ or none, and fills are independent of the result. At the updated 37.42% estimate, the chance of buying later must exceed [55.47%](../research/data/README.md#the-cost-of-waiting) to justify waiting. One observed path cannot estimate that chance.

## A second reading can change the forecast and leave the order alone

On 3 June a [timestamped revision](https://zh.wikipedia.org/wiki/Special:PermanentLink/92931296) recorded two-day advance turnout of 23.84%. At 12:04:37, one minute later, the offers were 50¢ YES and 60¢ NO. Use histories at that same two-day stage. Replacing the previous election's 21.20% lifts the mean from **59.14% to 60.51%**.

| Conversion to a probability | Repeat | Update | Price decision in both cases |
|---|---:|---:|---|
| Fraction of scenarios inside | 66.67% | 66.67% | Buy YES |
| Normal error around the mean, 8.38 points from earlier regional mean errors | 21.69% | 22.81% | Buy NO |

**The choice of error model reverses the side. The news changes neither decision.** June lacks a full book image in the checked hour before the decision. YES size is unknown. The more permissive check on NO alone gives a conditional loss of $3.048 on five shares, or a gain of $1.952 if the result had fallen outside the band.

Why distrust the simple vote? Outside Seoul, on the two election dates with at least two past scenarios, it gave the true band zero probability in **16/16** regions in 2022 and **7/15** in 2026. Five of those seven had a mean projection inside the correct band. Even hindsight reweighting cannot fix an empty band. [See the bound and a counterexample](../research/data/README.md#what-reweighting-can-fix).

Both readings describe one outcome. This retrospective case isolates what changes an order. A new election with a separately estimated error model would test whether the effect travels.

[Waiting for a better offer](waiting.md) · How often does a second chance like Seoul’s arrive?

[Compare Farrer](farrer.md) · Can a better prediction of the next count leave every order unchanged?
