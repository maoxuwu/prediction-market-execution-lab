"""Three synthetic votes. Score one causal prediction on four log-loss scales."""

import argparse
from collections import defaultdict
from fractions import Fraction as F
from itertools import permutations, product
from math import prod


ADOPT, GAP, NO = OUTCOMES = (0, 1, 2)
JOINT = -1
SCORES = (JOINT,) + OUTCOMES
PANEL = (
    (F(2, 5), F(1, 5), F(2, 5)),
    (F(2, 5), F(2, 5), F(1, 5)),
    (F(1, 5), F(2, 5), F(2, 5)),
    (F(3, 10), F(2, 5), F(3, 10)),
)
UNIFORM = (F(1, 3),) * 3
WORDS = tuple(product(OUTCOMES, repeat=3))
HISTORIES = tuple(
    prefix for size in range(3) for prefix in product(OUTCOMES, repeat=size)
)


def cell(forecast, outcome, score):
    """Probability assigned to what happened under the specified question."""
    if score == JOINT:
        return forecast[outcome]
    return forecast[score] if score == outcome else 1 - forecast[score]


def likelihood(forecasts, word, score):
    return prod(cell(q, y, score) for q, y in zip(forecasts, word, strict=True))


def best_reference(word, score):
    # The comparator stays fixed for all three votes.
    return max(likelihood([q] * len(word), word, score) for q in PANEL)


def joint_policy():
    """Normalize the best fixed-expert joint likelihood of each complete word."""
    mass = defaultdict(F)
    for word in WORDS:
        value = best_reference(word, JOINT)
        for size in range(4):
            mass[word[:size]] += value
    return {
        past: tuple(mass[past + (y,)] / mass[past] for y in OUTCOMES)
        for past in HISTORIES
    }


def repeat_probability(bits=72):
    """Rational approximation from below to the positive root of 113t² - 23t - 8."""
    if type(bits) is not int or bits < 8:
        raise ValueError("Use at least eight bisections")
    lo, hi = F(1, 3), F(2, 5)
    for _ in range(bits):
        mid = (lo + hi) / 2
        if 113 * mid**2 < 23 * mid + 8:
            lo = mid
        else:
            hi = mid
    return lo


def four_scores(t):
    """At each node, condition only on outcomes already revealed."""
    if not isinstance(t, F) or not F(1, 3) < t < F(2, 5):
        raise ValueError("Expected a rational repeat probability between 1/3 and 2/5")
    r = (1 + t) / (1 + 9 * t)
    policy = {(): UNIFORM}
    for i in OUTCOMES:
        policy[i,] = tuple(t if y == i else (1 - t) / 2 for y in OUTCOMES)
        for j in OUTCOMES:
            if i == j:
                policy[i, j] = tuple(1 - 2 * r if y == i else r for y in OUTCOMES)
            else:
                policy[i, j] = tuple(F(16 if y in (i, j) else 9, 41) for y in OUTCOMES)
    return policy


def check_policy(policy):
    if set(policy) != set(HISTORIES):
        raise ValueError("One forecast per observable history is required")
    for forecast in policy.values():
        if (len(forecast) != 3 or sum(forecast) != 1
                or not all(isinstance(p, F) and 0 < p <= F(2, 5) for p in forecast)):
            raise ValueError("Expected an exact distribution inside the forecast triangle")


def ratio(policy, word, score):
    forecasts = [policy[word[:i]] for i in range(len(word))]
    return best_reference(word, score) / likelihood(forecasts, word, score)


def maxima(policy):
    """Worst fixed-expert likelihood ratio for each log score."""
    check_policy(policy)
    return tuple(max(ratio(policy, word, score) for word in WORDS) for score in SCORES)


def challenge(t):
    """An opponent chooses a whole sequence and its scoring rule in advance."""
    r = (1 + t) / (1 + 9 * t)
    g = (1 - t) * (r / t + (1 - r) / (1 + t))
    for i, j, k in permutations(OUTCOMES):
        yield (i, i, j), JOINT, r
        yield (i, i, i), j, 1 - r
        for y in OUTCOMES:
            yield (i, j, y), JOINT, g * F(9 if y == k else 16, 41)


def certificate(t):
    """Enclose the optimal multiplier using 30 weighted cases and all 27 words."""
    policy = four_scores(t)
    gradients = {past: [F()] * 3 for past in HISTORIES}
    values = []
    for word, score, weight in challenge(t):
        values.append(ratio(policy, word, score))
        for i, y in enumerate(word):
            past = word[:i]
            hit = cell(policy[past], y, score)
            for candidate in OUTCOMES:
                same = candidate == y if score == JOINT else (candidate == score) == (y == score)
                if same:
                    gradients[past][candidate] += weight / hit

    # Concavity makes equal derivatives at a node a global maximum of
    # expected log likelihood subject to the three probabilities summing to one.
    if any(len(set(row)) != 1 or min(row) <= 0 for row in gradients.values()):
        raise ArithmeticError("The proposed lower bound failed at a forecast node")
    return min(values), max(maxima(policy))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="Print the decision diagram")
    args = parser.parse_args()
    t = repeat_probability()
    policy = four_scores(t)
    if args.svg:
        from research.one_forecast_chart import draw
        print(draw(policy), end="")
        return

    joint = joint_policy()
    low, high = certificate(t)
    print("Largest likelihood ratio over 27 complete sequences")
    print("Strategy                 Joint only       All four")
    for label, tree in (("Equal thirds", dict.fromkeys(HISTORIES, UNIFORM)),
                        ("Joint optimum", joint), ("Four scores", policy)):
        scores = maxima(tree)
        print(f"{label:24} {float(scores[0]):.9f}      {float(max(scores)):.9f}")
    print(f"Certified interval width for all four scores {float(high - low):.2e}")


if __name__ == "__main__":
    main()
