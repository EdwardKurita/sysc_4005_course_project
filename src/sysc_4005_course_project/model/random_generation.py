"""Random-variate generators for the model inputs."""

import numpy as np

def draw_bags(rng: np.random.Generator, pmf) -> int:
    """Number of checked bags, drawn from pmf = (P(B=0), P(B=1), P(B=2)) in config.bags.

    rng.choice with p= uses discrete inverse transform: it compares a Uniform(0, 1) draw
    against the cumulative probabilities and returns the first bag count that exceeds it.
    """
    return int(rng.choice(len(pmf), p=pmf))

def draw_occupancy(rng: np.random.Generator, seats: int, occupancy: int) -> int:
    """
    Works for both types of coach flights separately, binomial distribution for the
    type of ticket and the probability of occupancy. 

    For n seats, return the amount that will be occupied for a given flight and class
    based on the probability of occupancy for that class of seat.
    """
    return int(rng.binomial(n = seats, p = occupancy))

def draw_exponential(rng: np.random.Generator, mean: float) -> float:
    """Exponential value with the given mean, by inverse transform: X = -mean * ln(1 - U)."""
    return float(-mean * np.log(1 - rng.random()))

def draw_truncated_normal(
    rng: np.random.Generator, mean: float, variance: float, low: float, high: float
) -> float:
    """Normal value restricted to [low, high], by acceptance-rejection.

    Draws from the untruncated Normal(mean, variance) and redraws until the value is in range.
    """
    while True:
        x = rng.normal(mean, np.sqrt(variance))
        if low <= x <= high:
            return float(x)

def draw_check_in_time(rng: np.random.Generator, n_bags: int, boarding_pass_mean: float, bag_mean: float, other_delay_mean: float):
    """
    Produces the check in time for a single passenger with n bags according to the mean time of boarding pass check, bag check, and other delays
    Returns the totatl time that it takes to check in for this passenger:
    time to process boarding pass + time to process all bags + time spent on other delays
    """
    total = draw_exponential(rng, boarding_pass_mean)
    for _ in range(n_bags):
        total += draw_exponential(rng, bag_mean)
    total += draw_exponential(rng, other_delay_mean)
    return total
