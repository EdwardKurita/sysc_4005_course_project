import numpy as np
import pytest

from sysc_4005_course_project.model.config import load_config
from sysc_4005_course_project.model.model import (
    build_provincial_flights,
    build_provincial_passengers,
    commuter_departures,
    next_commuter_arrival,
)
from sysc_4005_course_project.model.seeding import load_base_seed, replication_streams

CFG = load_config()


def build(replication: int):
    """Return the provincial flights and passengers for one replication."""
    streams = replication_streams(load_base_seed(), replication)
    flights = build_provincial_flights(CFG, streams["provincial_occupancy"])
    return flights, build_provincial_passengers(CFG, streams["provincial_lead_time"], flights)


def test_flight_schedules():
    commuter = commuter_departures(CFG)
    assert (len(commuter), commuter[0], commuter[-1]) == (168, 30, 10050)

    flights, _ = build(0)
    assert len(flights) == 28
    assert (flights[0].departure_time, flights[-1].departure_time) == (360, 10080)


def test_every_booked_seat_has_one_passenger():
    flights, passengers = build(0)
    for flight in flights:
        classes = [p.pclass for p in passengers if p.flight_index == flight.index]
        assert classes.count("business") == flight.business_seats
        assert classes.count("coach") == flight.coach_seats
    assert len(passengers) == sum(f.business_seats + f.coach_seats for f in flights)


def test_provincial_passenger_times_are_consistent():
    flights, passengers = build(0)
    lead = CFG.provincial.lead_time
    for p in passengers:
        assert p.ptype == "provincial"
        assert p.departure_time == flights[p.flight_index].departure_time
        assert p.arrival_time == pytest.approx(p.departure_time - p.lead_time)
        assert 0 <= p.arrival_time <= p.departure_time
        assert lead.min_minutes <= p.lead_time <= lead.max_minutes
        assert p.refund_eligible == (p.lead_time >= 90)


def test_same_replication_repeats_and_different_replications_differ():
    assert build(0) == build(0)
    flights_0, passengers_0 = build(0)
    flights_1, passengers_1 = build(1)
    assert flights_0 != flights_1
    assert passengers_0 != passengers_1


def test_commuter_arrival_rate():
    rng = np.random.default_rng(12345)
    hours = 5_000
    count = 0
    previous = 0.0
    arrival = next_commuter_arrival(CFG, rng, previous)
    while arrival < hours * 60:
        assert arrival > previous
        count += 1
        previous = arrival
        arrival = next_commuter_arrival(CFG, rng, previous)

    # A Poisson count has variance equal to its mean.
    expected = 40 * hours
    assert abs(count - expected) <= 4 * np.sqrt(expected)
