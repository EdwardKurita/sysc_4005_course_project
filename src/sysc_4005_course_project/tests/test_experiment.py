import csv
import math

import pytest

from sysc_4005_course_project.model.config import load_config
from sysc_4005_course_project.model.simulation import run_replication
from sysc_4005_course_project.scripts.stats_analysis.compare import paired_comparison
from sysc_4005_course_project.scripts.experiment import (
    KPIS,
    confidence_interval,
    replications_needed,
    run_experiment,
    save_csv,
    summarize,
)

CFG = load_config()


def test_confidence_interval_hand_calculated():
    # mean 3, s = sqrt(2.5), t(0.975, 4) = 2.7764 from a t table
    mean, sd, half = confidence_interval([1, 2, 3, 4, 5])
    assert mean == 3
    assert sd == pytest.approx(math.sqrt(2.5))
    assert half == pytest.approx(2.7764 * math.sqrt(2.5) / math.sqrt(5), rel=1e-4)


def test_confidence_interval_needs_two_values():
    with pytest.raises(ValueError):
        confidence_interval([1.0])


def test_replications_needed():
    # Already precise enough: keep the pilot size
    assert replications_needed(sd=1, mean=1000, n=10, relative_precision=0.05) == 10
    # sd = 10, mean = 100, target half-width 5: need t * 10 / sqrt(R) <= 5, first true at R = 18
    r = replications_needed(sd=10, mean=100, n=10, relative_precision=0.05)
    assert r == 18
    # No variation needs no extra replications
    assert replications_needed(sd=0, mean=0, n=10, relative_precision=0.05) == 10


def test_run_experiment_matches_single_replications():
    rows = run_experiment(CFG, 2)
    assert [row["replication"] for row in rows] == [0, 1]
    for r, row in enumerate(rows):
        assert {k: v for k, v in row.items() if k != "replication"} == run_replication(CFG, r)


def test_summary_and_csv(tmp_path):
    rows = run_experiment(CFG, 3)
    summary = summarize(rows)
    assert {s["measure"] for s in summary if s["kpi"]} == set(KPIS)
    for s in summary:
        assert s["ci_low"] <= s["mean"] <= s["ci_high"]

    path = tmp_path / "out.csv"
    save_csv(rows, path)
    with path.open(encoding="utf-8") as f:
        saved = list(csv.DictReader(f))
    assert len(saved) == 3
    assert float(saved[1]["profit"]) == rows[1]["profit"]


def test_paired_comparison():
    reference = [{"replication": str(r), "profit": str(v)} for r, v in enumerate([10, 20, 30])]
    alternative = [{"replication": str(r), "profit": str(v)} for r, v in enumerate([12, 23, 31])]
    # differences 2, 3, 1: mean 2, s = 1, t(0.975, 2) = 4.3027 from a t table
    mean, low, high = paired_comparison(reference, alternative, "profit", 0.95)
    assert mean == 2
    assert high - mean == pytest.approx(4.3027 / math.sqrt(3), rel=1e-4)
    with pytest.raises(ValueError):
        paired_comparison(reference, alternative[:2], "profit", 0.95)
