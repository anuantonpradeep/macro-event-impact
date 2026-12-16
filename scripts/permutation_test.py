"""Permutation test for the surprise analysis.

For each event type, takes the rank correlation between the surprise and gold's reaction,
then shuffles the reactions 20,000 times to see how often chance alone gives a correlation
as strong. Run `dbt run` first, then: .venv/bin/python scripts/permutation_test.py
Results are printed and saved to docs/permutation_test_results.txt.
"""
import random
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "macro.duckdb"
OUT = ROOT / "docs" / "permutation_test_results.txt"
SHUFFLES = 20000
SEED = 1


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        for i in range(start, end + 1):
            ranks[order[i]] = (start + end) / 2 + 1
        start = end + 1
    return ranks


def correlation(a, b):
    n = len(a)
    mean_a, mean_b = sum(a) / n, sum(b) / n
    spread_a = sum((x - mean_a) ** 2 for x in a) ** 0.5
    spread_b = sum((y - mean_b) ** 2 for y in b) ** 0.5
    return sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b)) / (spread_a * spread_b)


def permutation_test(x, y):
    rank_x, rank_y = average_ranks(x), average_ranks(y)
    observed = correlation(rank_x, rank_y)
    rng = random.Random(SEED)
    shuffled = rank_y[:]
    as_strong = 0
    for _ in range(SHUFFLES):
        rng.shuffle(shuffled)
        if abs(correlation(rank_x, shuffled)) >= abs(observed) - 1e-12:
            as_strong += 1
    p_value = (as_strong + 1) / (SHUFFLES + 1)
    return observed, p_value


con = duckdb.connect(str(DB), read_only=True)
lines = [f"Spearman rank correlation with a permutation test ({SHUFFLES} shuffles, seed {SEED})",
         "p = share of shuffles with a correlation at least as strong (counted as (hits + 1) / (shuffles + 1))",
         "",
         f"{'event':<8}{'events':>7}  {'question':<34}{'rho':>7}{'p':>10}"]

questions = [
    ("size of surprise vs range ratio", "abs_surprise", "release_range_ratio"),
    ("surprise vs move in release bar", "surprise", "release_move"),
    ("surprise vs move in first 30 min", "surprise", "move_30m"),
]
for event_type in ["NFP", "US_CPI"]:
    for question, x_col, y_col in questions:
        rows = con.execute(
            f"select round({x_col}, 6), {y_col} from fct_event_surprise where event_type = ? order by event_id",
            [event_type],
        ).fetchall()
        rho, p = permutation_test([r[0] for r in rows], [r[1] for r in rows])
        p_text = "<0.0001" if p < 0.0001 else f"{p:.4f}"
        lines.append(f"{event_type:<8}{len(rows):>7}  {question:<34}{rho:>7.2f}{p_text:>10}")

text = "\n".join(lines)
print(text)
OUT.write_text(text + "\n")
