# Why a coin toss gives the exact worst case

In the [four-district example](exchangeability.md#score-a-particular-list), an even chance of AB or CD gives every leader a 50% chance of winning. The expected score is $257/107$. Could a more complicated pattern of joint wins score higher while keeping all four chances equal?

**No.** The same calculation works for any number of districts. Sort the forecast odds. For each possible cut, score the list above the cut and the list below it. Take the largest average of the two scores. That number is the smallest divisor that makes the [list score](exchangeability.md) an evidence factor under equal marginal chances.

The equal chance in this statement is a marginal probability before the number of winners is revealed. We allow any dependence between districts.

## The formula

Write $N$ for the set of districts, $a_i>0$ for the odds assigned to district $i$ and $S$ for the subset where the leader wins. The score and the best complementary average are

$$
W(S)=c_{|S|}\prod_{i\in S}a_i,\qquad
B=\max_S \frac{W(S)+W(N\setminus S)}{2}.
$$

In the replay, $c_k$ is the reciprocal of the mean odds product over lists of size $k$. This makes both endpoint scores 1. If every leader has a specified win probability $p$, the largest expected score is

$$
1+2\min(p,1-p)(B-1).
$$

A fair coin toss between a best pair achieves $B$ when $p=1/2$. For $p<1/2$, use that coin toss with probability $2p$ and give everyone a loss otherwise. For $p>1/2$, use it with probability $2(1-p)$ and give everyone a win otherwise. If $p$ is unknown, the worst case is $B$ because the empty list paired with the full list already gives 1.

**Why check only cuts?** Holding $k$ fixed and writing $x$ for the selected odds product, twice the pair average is

$$
c_kx+c_{n-k}\frac{\prod_i a_i}{x}.
$$

It is convex in $x>0$. The largest value must occur at one of the two extremes. Those lists take the largest or smallest $k$ odds. The complement of a bottom group is a top group. Tied odds can go in either order.

## Why other joint distributions cannot beat it

The argument needs positive **log-convex** coefficients, meaning $c_k^2\le c_{k-1}c_{k+1}$. For the replay this follows from Newton’s inequalities for the elementary symmetric sums $e_k$ of the odds. A short verification uses the polynomial $f(x)=\prod_i(1+a_ix)$. Its derivative $g=f^{(k-1)}$ has $n-k+1$ negative real roots counting multiplicity. Applying the sum-of-squares inequality to their reciprocals gives

$$
g(0)g''(0)\le\frac{n-k}{n-k+1}g'(0)^2.
$$

Substitute $f^{(k)}(0)=k!e_k$ and $c_k=\binom nk/e_k$ to obtain the desired inequality.

Begin with strictly log-convex coefficients. We first establish a fact about an optimal distribution. After setting aside any mass on the empty and full lists, its remaining mass can be split into equal-weight complementary pairs. In this proof a row is a list with positive mass.

### 1. Order the rows and the districts

Maximising the mean score at fixed $p$ is a finite linear program. The constraints fix total probability and each district’s marginal. By linear programming duality there are a constant $H$ and district coefficients $v_i$ such that

$$
W(S)\le H+v(S),\qquad v(S)=\sum_{i\in S}v_i,
$$

with equality on every row of an optimal distribution. Indeed, the right side has the same expectation $H+p\sum_i v_i$ for every feasible distribution. The optimal bound equals the optimal mean, so any strict gap must have zero mass.

Removing the endpoint rows preserves equality of the marginal masses. If any rows remain, group districts that always occur together. Distinct groups each occur without the other on some row, since their total masses are equal.

Equal odds lie in the same group. Average their dual coefficients by symmetry. With the other districts fixed and $j$ selected out of a tied block, the score is proportional to $c_{b+j}a^j$, where $b$ counts the selected districts outside the block. This sequence is strictly convex. The upper bound is affine in $j$, so an interior point cannot give equality.

Order rows by decreasing score, breaking ties arbitrarily. If $X$ comes before $Y$, swapping $i\in X\setminus Y$ with $j\in Y\setminus X$ in each row gives

$$
W(Y)(a_i/a_j-1)\le v_i-v_j\le W(X)(1-a_j/a_i).
$$

The two bounds are incompatible with $a_i<a_j$. Equal odds have already been grouped. So $a_i>a_j$ and $v_i>v_j$. Because each pair of groups occurs separately in both directions, every coordinate in one group ranks above every coordinate in the other, by both odds and coefficient. Order groups accordingly.

Let $P$ be the union of groups with positive **total** coefficient and $D$ the rest. Both sides occur. Otherwise take two incomparable rows, which must exist if any non-endpoint rows remain. Strict log convexity gives

$$
W(X)W(Y)<W(X\cap Y)W(X\cup Y).
$$

Applying the affine bound on the right and equality on the left gives $v(X\setminus Y)v(Y\setminus X)<0$. The differences are unions of groups, so some groups have positive totals and others have negative totals.

### 2. Count what enters and leaves

Write $X_P=X\cap P$ and similarly for the other parts. Two rules hold whenever $X$ precedes $Y$. Sizes count individual districts.

* If $Y$ gains any groups in $P$, then $X_D\subseteq Y_D$ and $|Y_D\setminus X_D|>|X_P\setminus Y_P|$.
* If $X$ loses any groups in $D$, then $Y_P\subseteq X_P$ and $|X_P\setminus Y_P|\ge |Y_D\setminus X_D|$.

For the first rule, the inclusion follows from the ordering just proved. Move the whole block $J=Y_P\setminus X_P$ from $Y$ to $X$. The new product of scores is at most

$$
(W(X)+v(J))(W(Y)-v(J))<W(X)W(Y).
$$

The odds factors cancel. For a strictly log-convex sequence the product of two coefficients with a fixed sum of indices increases strictly as the indices move apart. The transfer can reduce the product only if $|Y|>|X|+|J|$. This is the first size comparison. Moving $X_D\setminus Y_D$ from $X$ to $Y$ proves the second. The transferred coefficient may be zero, which explains the weak inequality.

### 3. Find the two complementary rows

Take the last group $t$ in $P$. Every row $Y$ containing $t$, unless it equals $P$, satisfies

$$
|Y_D|>|P\setminus Y_P|.
$$

To see why, if a group before $t$ is missing, take the last such group $i$. Some row contains $i$ without $t$. It must come earlier by the swap inequality. Continue from that row with target $i$. The target index strictly decreases. The resulting chain covers all of $P$ because we always went back to the last missing group. Reading the chain forwards, each step gains a group in $P$. The first rule shows that the $D$ parts are nested and grow by more than the losses in $P$. Those losses include every group missing at the end. If the chain has one row, it already contains all of $P$.

Now suppose $P$ never occurs. Among rows containing $t$, take the distinct inclusion-minimal $D$ parts, one row per part, in the original order $Y^1,\ldots,Y^s$. They are pairwise incomparable, so the second rule makes their $P$ parts nested in decreasing order. Thus

$$
\sum_{j<s}|Y^{j+1}_D\setminus Y^j_D|
 \le |Y^1_P\setminus Y^s_P|
 \le |P\setminus Y^s_P|
 < |Y^s_D|.
$$

At least one district in the last $D$ part must have been present throughout. Every other $D$ part from a row containing $t$ contains a minimal one. So whenever $t$ occurs, that district occurs. Their marginal masses are equal, forcing them to be in the same group. That contradicts their placement on opposite sides.

Therefore $P$ is a row. To obtain $D$, reverse both orders and exchange the two sides. The two counting rules trade places. The chain now gives a weak inequality, but the sum over successive minimal parts is strict if there are at least two. If there is only one minimal part, the weak chain bound still forces it to be nonempty unless the desired row is already present. The same contradiction proves that $D$ is a row too.

### 4. Remove a pair and repeat

Subtract the smaller of the two row masses from **both** rows. At least one disappears. The remaining marginal masses stay equal, and every remaining row still attains its affine bound. Regroup and repeat until only endpoints remain.

The total mass in complementary pairs can be at most $2\min(p,1-p)$. Each pair averages at most $B$, which is at least the mean of the two endpoint scores. Thus the best choice puts the maximum possible mass on a best pair, filling the balance with the appropriate endpoint.

For non-strict log convexity replace $c_k$ by $c_k(1+\epsilon)^{k^2}$ for $\epsilon>0$. The argument with the perturbed endpoint scores applies. Let $\epsilon$ decrease to zero. Every score converges, and the change in the optimum is bounded by the largest change in a single score. This proves the value formula, even when an optimal distribution itself need not split into pairs.

## A check on the assumption

Keep both endpoint scores at 1, but take odds $(2,2,1)$ and coefficients $(1,1,1/8,1/4)$. These coefficients violate log convexity. The best complementary average is $9/8$. Giving each singleton probability $1/3$ achieves $5/3$ with equal chances. A coin toss can miss the worst case if the score changes.

The [tests](../tests/test_exchangeability.py) enumerate all 43 vertices of the four-district equal-chance problem. They also solve the fixed-rate equations at $1/3$, $1/2$ and $3/4$. Fixing a rate can create new vertices. The enumeration includes supports smaller than the number of constraints by allowing zero mass in a full basis.

~~~sh
python3 -m unittest discover -s tests -p 'test_exchangeability.py'
~~~

[Return to the election replay](exchangeability.md) · [Exact calculation](../research/exchangeability.py)
