"""Compares alternatives with a reference config using paired-t confidence intervals.

    uv run compare baseline checkin_1B_4C checkin_2B_4C

Reads data/<name>_replications.csv for each config (run `uv run experiment` first). Replication r
of every config uses the same random numbers, so the differences alt(r) - reference(r) are paired.
With k alternatives, each interval uses confidence 1 - 0.05/k (Bonferroni), so for each KPI the
k intervals hold together with at least 95% confidence.
"""

import argparse
import csv

from sysc_4005_course_project.scripts.experiment import DATA_DIR, KPIS, confidence_interval, save_csv


def load_replications(name: str) -> list[dict]:
    with (DATA_DIR / f"{name}_replications.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def paired_comparison(reference: list[dict], alternative: list[dict], kpi: str,
                      confidence: float) -> tuple[float, float, float]:
    """Mean difference (alternative - reference) and its paired-t confidence interval."""
    if [r["replication"] for r in reference] != [r["replication"] for r in alternative]:
        raise ValueError("configs must use the same replications to be paired")
    diffs = [float(a[kpi]) - float(b[kpi]) for a, b in zip(alternative, reference)]
    mean, _, half = confidence_interval(diffs, confidence)
    return mean, mean - half, mean + half


def compare(reference: str, alternatives: list[str]) -> list[dict]:
    confidence = 1 - 0.05 / len(alternatives)
    ref_rows = load_replications(reference)
    results = []
    for alt in alternatives:
        alt_rows = load_replications(alt)
        for kpi in KPIS:
            mean, low, high = paired_comparison(ref_rows, alt_rows, kpi, confidence)
            results.append({
                "alternative": alt,
                "kpi": kpi,
                "mean_difference": mean,
                "ci_low": low,
                "ci_high": high,
                "confidence": confidence,
                "significant": low > 0 or high < 0,
            })
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Paired-t comparison of alternatives with a reference.")
    parser.add_argument("reference", help="reference config name, e.g. baseline")
    parser.add_argument("alternatives", nargs="+", help="alternative config names")
    args = parser.parse_args()

    results = compare(args.reference, args.alternatives)
    print(f"\nDifferences (alternative - {args.reference}), paired-t, "
          f"{results[0]['confidence']:.2%} each (Bonferroni, k = {len(args.alternatives)})\n")
    print(f"{'alternative':24s} {'kpi':28s} {'difference':>14s} {'confidence interval':>30s}")
    for r in results:
        ci = f"[{r['ci_low']:,.2f}, {r['ci_high']:,.2f}]"
        mark = "" if r["significant"] else "  (not significant)"
        print(f"{r['alternative']:24s} {r['kpi']:28s} {r['mean_difference']:14,.2f} {ci:>30s}{mark}")

    path = DATA_DIR / f"comparison_vs_{args.reference}.csv"
    save_csv(results, path)
    print(f"\nSaved data/{path.name}")


if __name__ == "__main__":
    main()
