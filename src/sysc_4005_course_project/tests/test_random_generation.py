import numpy as np
import pytest

from sysc_4005_course_project.model.config import load_config
from sysc_4005_course_project.model.random_generation import (
    draw_bags,
    draw_check_in_time,
    draw_exponential,
    draw_truncated_normal,
)

BAGS = load_config().bags
N = 100_000


@pytest.mark.parametrize(("ptype", "mean"), [("commuter", 0.35), ("provincial", 0.90)])
def test_bag_draws_match_distribution(ptype, mean):
    rng = np.random.default_rng(12345)
    pmf = np.array(BAGS[ptype])
    draws = np.array([draw_bags(rng, pmf) for _ in range(N)])

    assert set(draws) == {0, 1, 2}
    # Within 4 standard errors of the theoretical values: a false failure is very unlikely.
    observed = np.bincount(draws, minlength=3) / N
    assert np.all(np.abs(observed - pmf) <= 4 * np.sqrt(pmf * (1 - pmf) / N))
    assert abs(draws.mean() - mean) <= 4 * draws.std(ddof=1) / np.sqrt(N)


def test_exponential_matches_distribution():
    rng = np.random.default_rng(12345)
    draws = np.array([draw_exponential(rng, 1.5) for _ in range(N)])

    assert draws.min() >= 0
    assert abs(draws.mean() - 1.5) <= 4 * 1.5 / np.sqrt(N)
    # P(X > mean) = e^-1 for any exponential, which checks the shape as well as the mean.
    p = np.exp(-1)
    assert abs((draws > 1.5).mean() - p) <= 4 * np.sqrt(p * (1 - p) / N)


def test_lead_time_matches_distribution():
    lead = load_config().provincial.lead_time
    rng = np.random.default_rng(12345)
    draws = np.array([
        draw_truncated_normal(rng, lead.mean, lead.variance, lead.min_minutes, lead.max_minutes)
        for _ in range(N)
    ])

    # The limits are over 10 standard deviations out, so the mean and variance barely change.
    assert abs(draws.mean() - 75) <= 4 * np.sqrt(50 / N)
    assert abs(draws.var(ddof=1) - 50) <= 4 * 50 * np.sqrt(2 / (N - 1))


def test_truncated_normal_stays_inside_tight_limits():
    # The baseline limits almost never reject a value, so use tight ones to test truncation.
    rng = np.random.default_rng(12345)
    draws = np.array([draw_truncated_normal(rng, 75, 50, 70, 80) for _ in range(10_000)])

    assert draws.min() >= 70
    assert draws.max() <= 80
    # Rejected values are redrawn, not moved to the limits.
    assert not np.any((draws == 70) | (draws == 80))


@pytest.mark.parametrize("n_bags", [0, 1, 2])
def test_check_in_time_matches_distribution(n_bags):
    checkin = load_config().checkin
    rng = np.random.default_rng(12345)
    draws = np.array([
        draw_check_in_time(rng, n_bags, checkin.boarding_pass_mean_min,
                           checkin.per_bag_mean_min, checkin.other_delay_mean_min)
        for _ in range(N)
    ])

    # Sum of independent exponentials: means add, and so do variances (variance = mean^2).
    mean = 2 + n_bags * 1 + 3
    variance = 2**2 + n_bags * 1**2 + 3**2
    assert draws.min() > 0
    assert abs(draws.mean() - mean) <= 4 * np.sqrt(variance / N)
    # Var(sample variance) is about (excess kurtosis + 2) * variance^2 / N; 10 is a safe bound here.
    assert abs(draws.var(ddof=1) - variance) <= 4 * variance * np.sqrt(10 / N)
