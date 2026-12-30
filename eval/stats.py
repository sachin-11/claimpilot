"""Small-sample statistics for evaluation reports (pure, standard library only).

A 40-claim evaluation moves by 2.5 points when ONE claim changes, so every rate is reported with an
interval, and two configurations are compared claim by claim (paired), never by their averages."""

from math import comb, sqrt


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson score interval of a proportion. Unlike p +/- z*se it stays inside [0, 1] and does
    not collapse to zero width at 0% or 100% (5/5 is 57-100%, not 'certain')."""
    if n == 0:
        return None
    p = successes / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar_exact(only_a: int, only_b: int) -> float:
    """Two-sided exact McNemar p-value. `only_a` / `only_b` = cases that only A / only B got right.
    Cases both got right or both got wrong say nothing about which one is better."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(only_a, only_b) + 1)) / 2**n
    return min(1.0, 2 * tail)


def paired_comparison(a: dict[str, bool], b: dict[str, bool]) -> dict[str, object]:
    """Compare two runs on the cases both have. Values: case id -> correct?"""
    shared = sorted(a.keys() & b.keys())
    fixed = [c for c in shared if b[c] and not a[c]]
    broken = [c for c in shared if a[c] and not b[c]]
    return {
        "n": len(shared),
        "a_correct": sum(a[c] for c in shared),
        "b_correct": sum(b[c] for c in shared),
        "fixed": fixed,
        "broken": broken,
        "p_value": mcnemar_exact(len(broken), len(fixed)),
    }
