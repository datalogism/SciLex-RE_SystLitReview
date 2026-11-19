"""Agreement measures for set-valued annotations (standard library only).

- ``masi(a, b)``: MASI distance (Passonneau 2006) between two sets of values.
- ``alpha(units)``: Krippendorff's alpha with any distance, for any number of coders per
  unit (units with fewer than two values are not pairable and are ignored).
- ``alpha_parts(units)``: the observed/expected disagreement sums, so that alphas can be
  pooled over several dimensions without mixing their value spaces.
- ``bootstrap(...)``: percentile confidence interval, resampling papers (clusters).

A unit is the list of value sets that the coders gave to one (paper, dimension) cell,
e.g. ``[frozenset({"RE", "NER"}), frozenset({"RE"})]``.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from typing import Callable, Iterable, Sequence

Value = frozenset
Unit = Sequence[Value]


def norm(values: Iterable[str]) -> Value:
    """Normalise a set of codes: trim, case-fold, drop empty strings."""
    return frozenset(v.strip().casefold() for v in values if v and v.strip())


def masi(a: Value, b: Value) -> float:
    """MASI distance: 1 - Jaccard x monotonicity weight (0 = identical sets)."""
    if a == b:
        return 0.0
    union = len(a | b)
    jaccard = len(a & b) / union if union else 1.0
    if a <= b or b <= a:
        weight = 2 / 3
    elif a & b:
        weight = 1 / 3
    else:
        weight = 0.0
    return 1.0 - jaccard * weight


def nominal(a: Value, b: Value) -> float:
    """Nominal distance on whole sets: 0 if identical, 1 otherwise."""
    return 0.0 if a == b else 1.0


def alpha_parts(units: Iterable[Unit], distance: Callable = masi) -> tuple[float, float, int]:
    """Return (Do x n, De x n, n): observed and expected disagreement scaled by n,
    where n is the number of pairable values. alpha = 1 - Do/De."""
    observed, pool = 0.0, Counter()
    n = 0
    for unit in units:
        m = len(unit)
        if m < 2:
            continue
        n += m
        s = sum(distance(unit[i], unit[j]) for i in range(m) for j in range(m) if i != j)
        observed += s / (m - 1)
        pool.update(unit)
    if n < 2:
        return 0.0, 0.0, n
    # expected disagreement over all pairs of pairable values, from value counts
    items = list(pool.items())
    total = 0.0
    for i, (a, ca) in enumerate(items):
        for b, cb in items[i + 1:]:
            total += 2 * ca * cb * distance(a, b)
    expected = total / (n - 1)
    return observed, expected, n


def alpha(units: Iterable[Unit], distance: Callable = masi) -> float:
    """Krippendorff's alpha. 1 = perfect agreement, 0 = chance level, < 0 = systematic
    disagreement. NaN when nothing is pairable; 1.0 when there is no variation at all."""
    do, de, n = alpha_parts(list(units), distance)
    if n < 2:
        return math.nan
    if de == 0:
        return 1.0 if do == 0 else math.nan
    return 1.0 - do / de


def pooled_alpha(units_by_dim: dict[str, list[Unit]], distance: Callable = masi) -> float:
    """Alpha pooled over dimensions: disagreements are summed, but expected disagreement
    is computed within each dimension (values of different dimensions are never paired)."""
    do_sum = de_sum = 0.0
    for units in units_by_dim.values():
        do, de, n = alpha_parts(units, distance)
        if n >= 2:
            do_sum += do
            de_sum += de
    return 1.0 - do_sum / de_sum if de_sum else math.nan


def bootstrap(clusters: dict, statistic: Callable[[list], float], n_boot: int = 1000,
              seed: int = 13, level: float = 0.95) -> tuple[float, float]:
    """Percentile CI of ``statistic(list_of_cluster_items)`` resampling cluster ids
    (here: papers) with replacement."""
    rng = random.Random(seed)
    ids = list(clusters)
    if len(ids) < 2:
        return math.nan, math.nan
    stats = []
    for _ in range(n_boot):
        sample = []
        for cid in (rng.choice(ids) for _ in ids):
            sample.extend(clusters[cid])
        value = statistic(sample)
        if not math.isnan(value):
            stats.append(value)
    if not stats:
        return math.nan, math.nan
    stats.sort()
    lo = stats[int((1 - level) / 2 * (len(stats) - 1))]
    hi = stats[int((1 + level) / 2 * (len(stats) - 1))]
    return lo, hi


def interpret(a: float) -> str:
    """Krippendorff (2004) reading: >= .800 reliable, .667-.800 tentative, below: not."""
    if math.isnan(a):
        return "n/a"
    if a >= 0.8:
        return "good"
    if a >= 0.667:
        return "tentative"
    if a >= 0.4:
        return "moderate"
    if a >= 0.2:
        return "fair"
    return "poor"


def set_scores(gold: Value, pred: Value) -> tuple[int, float, float]:
    """(exact, precision, recall) of one predicted set against one gold set."""
    exact = int(gold == pred)
    tp = len(gold & pred)
    precision = tp / len(pred) if pred else 0.0
    recall = tp / len(gold) if gold else 0.0
    return exact, precision, recall


if __name__ == "__main__":  # self-test
    A, B, C = frozenset({"x"}), frozenset({"x", "y"}), frozenset({"z"})
    assert masi(A, A) == 0 and abs(masi(A, B) - (1 - 0.5 * 2 / 3)) < 1e-9 and masi(A, C) == 1
    assert alpha([[A, A], [C, C], [B, B]]) == 1.0
    assert alpha([[A, C], [C, A]]) < 0
    print("agreement.py self-test passed")
