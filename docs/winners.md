# How many won, and which ones?

In 2004, **20 of 26** first-round leaders won their Czech Senate runoffs. Giving the districts a common historical election almost doubled the probability assigned to exactly 20 wins, from 4.17% to 8.08%. Given 20 wins, the model assigned **35% less probability** to the particular set of leaders who won.

The probability of that exact outcome still rose by 26%. The gain on the count outweighed the loss on the identities.

![Two horizontal bar charts. The count improves in Czech runoffs and worsens in Swiss votes. The change for the particular winners goes the other way in both.](winners.svg)

Each comparison keeps all the individual probabilities fixed. The alternative to independence changes how outcomes move together. The Czech and Swiss alternatives are different forecasts, so compare scores **within each row**.

| Alternative minus independent | Dates | Items | How many | Which ones, given how many | Combined |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared historical election, Czech runoffs | 11 | 283 | −0.028185 | +0.004796 | −0.023389 |
| Learned mixture, Swiss votes | 42 | 111 | +0.014136 | −0.002850 | +0.011286 |

## What the two scores measure

For the set of successes A, let s be its size. The probability of that set is the probability of exactly s successes multiplied by the probability of that particular set given s. Take the negative natural log of each probability and divide by the number of items on the date. The two parts add up to the joint loss. Average dates equally. **Lower is better.**

The forecast precedes the vote. Splitting its score afterwards says where it did well. The model never gets to see the total before predicting who wins. An individual contract on a single winner would have the same model probability under either forecast.

## A trap in the calculation

Imagine two equally likely scenarios for two races. Within each scenario the races are independent. Ask for the chance that only the first leader wins.

| Scenario | First wins | Second wins | Only first | Exactly one | First given exactly one |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 1/2 | 1/2 | 1/4 | 1/2 | 1/2 |
| B | 1/4 | 3/4 | 1/16 | 5/8 | 1/10 |
| Mixture | 3/8 | 5/8 | 5/32 | 9/16 | **5/18** |

Averaging the last column gives 3/10. That misses a change in the scenario weights. Once exactly one leader has won, scenario B is more likely. Its weight rises from 1/2 to 5/9. Mix the two joint probabilities first, then divide 5/32 by 9/16.

## How the historical forecasts work

**Czech Senate, 2004–2024.** Use the [same two forecasts as the count study](counts.md). In one, each district independently draws from previous runoff elections. In the other, all districts share one draw and their outcomes are independent given that draw. The code integrates over every earlier election. It removes the void 2016 race by summing out its two outcomes in each component, retaining the original weights.

**Swiss federal votes, 2010–2025.** Start with the [parliamentary recommendation model](swiss.md). For each date mix three ways to use the same probabilities.

1. Draw separately for every proposal.
2. Draw one uniform number. Every proposal with a higher probability passes.
3. Shuffle the proposals and lay intervals of those lengths end to end. Mark a uniform offset and every point one unit farther along. A proposal passes when its interval contains a mark. This keeps the total within one of its mean. Average all orders exactly, up to five proposals.

Start with uniform density over the triangle of possible mixture weights. Each completed test date multiplies that density by the probability assigned to the whole observed set. Use the resulting mean weights next time. Both the individual forecast and the mixture can learn only from dates strictly more than seven days earlier. A single-proposal date leaves the mixture weights unchanged.

The [Swiss table](../research/data/README.md#swiss-federal-votes) groups proposals with identical inputs. All three models give equal probabilities to outcomes that just swap labels inside a group. We can place the recorded successes in any order in that group to evaluate one exact outcome. Multiplying by the number of possible placements would score the coarser event of observing the group's total.

On **13 February 2022**, one of four proposals passed. The mixture gave that count a lower probability than independence did, 22.84% versus 27.45%. Given a single adoption, the probability of identifying the proposal that passed rose from 1.14% to 3.97%. Across the archive, the mixture put more probability on the observed set on 22 of 35 multi-proposal days. The losses on the other 13 days outweighed those gains. Seven single-proposal days tied.

## Run it offline

From the repository root with Python 3.10+ and the standard library, run

```sh
python3 -m research.winners
python3 -m research.winners --daily
python3 -m research.winners --svg
python3 -m unittest discover -s tests -p 'test_winners.py'
```

[Forecasts and scoring](../research/winners.py) · [Enumeration and timing checks](../tests/test_winners.py)

The examples were chosen after inspecting the scores. These are historical reconstructions with later data releases. The archive cannot establish receipt times or tradable prices.

Statistical data © Český statistický úřad (ČSÚ) 2026. Swissvotes – die Datenbank der eidgenössischen Volksabstimmungen, Année Politique Suisse, Universität Bern. The scores and chart adapt the [Czech](../research/data/README.md#czech-senate-runoffs) and [Swiss](../research/data/README.md#swiss-federal-votes) tables under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Neither institution endorsed this analysis.
