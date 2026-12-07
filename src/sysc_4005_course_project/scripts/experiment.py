"""Runs many replications of one config, saves them to a CSV, and prints 95% confidence intervals.

    uv run experiment                          # baseline, replications from the config
    uv run experiment config/alt.toml -n 30    # another config, 30 replications

Replication r uses the same random streams under every config (common random numbers), so the
CSVs of two configs can be compared replication by replication.
"""

import argparse
import csv
import math
from pathlib import Path

import numpy as np
from scipy import stats

from sysc_4005_course_project.model.config import CONFIG_DIR, Config, load_config
from sysc_4005_course_project.model.seeding import load_base_seed
from sysc_4005_course_project.model.simulation import run_replication

DATA_DIR = CONFIG_DIR.parent / "data"

# The four principal KPIs from the report
KPIS = (
    "checkin_coach_mean_wait",
    "provincial_missed_pct",
    "security_coach_utilization",
    "profit",
)


def run_experiment(cfg: Config, replications: int, base_seed: int | None = None) -> list[dict]:
    """Runs replications 0 .. replications-1 and returns one results dict per replication."""
    seed = load_base_seed() if base_seed is None else base_seed
    rows = []
    for r in range(replications):
        rows.append({"replication": r, **run_replication(cfg, r, seed)})
        print(f"  replication {r + 1}/{replications} done", end="\r")
    print()
    return rows


def save_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def confidence_interval(values, confidence: float = 0.95) -> tuple[float, float, float]:
    """
    Returns (mean, sample standard deviation, half-width) of a t confidence interval
    for the mean: half-width = t(1 - alpha/2, n - 1) * s / sqrt(n).
    """
    x = np.asarray(values, dtype=float)
    n = len(x)
    if n < 2:
        raise ValueError("need at least 2 replications for a confidence interval")
    mean = float(x.mean())
    sd = float(x.std(ddof=1))
    t = stats.t.ppf(1 - (1 - confidence) / 2, n - 1)
    return mean, sd, float(t * sd / math.sqrt(n))


def replications_needed(sd: float, mean: float, n: int, relative_precision: float) -> int:
    """
    Replications needed for a half-width of at most relative_precision * |mean|, using the
    pilot's standard deviation: smallest R >= n with t(0.975, R - 1) * sd / sqrt(R) <= target.
    """
    target = relative_precision * abs(mean)
    if sd == 0:
        return n
    if target == 0:
        return math.inf
    r = n
    while stats.t.ppf(0.975, r - 1) * sd / math.sqrt(r) > target:
        r += 1
    return r


def summarize(rows: list[dict], relative_precision: float = 0.05) -> list[dict]:
    """One row per measure: mean, sd, 95% CI, and (for the KPIs) replications needed."""
    n = len(rows)
    summary = []
    for key in rows[0]:
        if key == "replication":
            continue
        mean, sd, half = confidence_interval([row[key] for row in rows])
        summary.append({
            "measure": key,
            "kpi": key in KPIS,
            "mean": mean,
            "sd": sd,
            "ci_low": mean - half,
            "ci_high": mean + half,
            "half_width": half,
            "replications_needed": (
                replications_needed(sd, mean, n, relative_precision) if key in KPIS else ""
            ),
        })
    return summary


def print_summary(summary: list[dict], n: int, relative_precision: float) -> None:
    print(f"\n{n} replications, 95% confidence intervals (* = principal KPI)\n")
    print(f"{'measure':34s} {'mean':>14s} {'half-width':>12s} {'95% CI':>31s}")
    for s in summary:
        name = ("* " if s["kpi"] else "  ") + s["measure"]
        ci = f"[{s['ci_low']:,.2f}, {s['ci_high']:,.2f}]"
        print(f"{name:34s} {s['mean']:14,.2f} {s['half_width']:12,.2f} {ci:>31s}")
    print(f"\nReplications needed for a half-width within ±{relative_precision:.0%} of the mean:")
    for s in summary:
        if s["kpi"]:
            print(f"  {s['measure']:32s} {s['replications_needed']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run replications of one or more configs.")
    parser.add_argument("configs", nargs="*", default=[CONFIG_DIR / "baseline.toml"], type=Path,
                        help="config files (default: config/baseline.toml)")
    parser.add_argument("-n", "--replications", type=int,
                        help="number of replications (default: from the config)")
    parser.add_argument("--precision", type=float, default=0.05,
                        help="target relative half-width used for replications needed (default 0.05)")
    args = parser.parse_args()

    # PowerShell passes config/*.toml through unexpanded, so expand patterns here
    paths = [p for arg in args.configs for p in (sorted(arg.parent.glob(arg.name)) or [arg])]
    for path in paths:
        cfg = load_config(path)
        n = args.replications or cfg.simulation.replications
        print(f"Running {n} replications of {cfg.name}")
        rows = run_experiment(cfg, n)
        summary = summarize(rows, args.precision)

        save_csv(rows, DATA_DIR / f"{cfg.name}_replications.csv")
        save_csv(summary, DATA_DIR / f"{cfg.name}_summary.csv")
        print_summary(summary, n, args.precision)
        print(f"\nSaved data/{cfg.name}_replications.csv and data/{cfg.name}_summary.csv\n")


if __name__ == "__main__":
    main()
