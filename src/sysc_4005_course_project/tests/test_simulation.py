import pytest

from sysc_4005_course_project.model.config import CONFIG_DIR, load_config
from sysc_4005_course_project.model.model import Passenger, provincialFlight
from sysc_4005_course_project.model.simulation import Simulation, run_replication

CFG = load_config()


def provincial(pclass, arrival, check_in, security, departure=360.0):
    lead = departure - arrival
    return Passenger(
        ptype="provincial", pclass=pclass, arrival_time=arrival, n_bags=0,
        check_in_time=check_in, security_time=security, flight_index=0,
        departure_time=departure, lead_time=lead, refund_eligible=lead >= 90,
    )


def test_hand_calculated_case():
    """
    One provincial flight at 360 with 2 business + 4 coach passengers, and one commuter.
    Baseline servers: 1 business counter, 3 coach counters, 1 business screen, 2 coach screens.

    Coach A, B, C arrive at 300, check in 300-310 on three counters. Security has 2 coach
    screens: A and B screen 310-315, C waits until 315 and screens 315-320. All three board.
    Coach D arrives at 355, checks in 355-365, after departure: missed at check-in.
    Business E arrives at 250 (lead 110), checks in 250-370: still being served at departure,
        so missed when check-in ends. Refund-eligible: $1,000.
    Business F arrives at 255 (lead 105) and queues behind E. Removed at 360: missed, $1,000.
    Commuter G arrives at 0, checks in 0-4, screens 4-6, boards the 30 flight: gate wait 24.
    """
    coach = [provincial("coach", 300, 10, 5) for _ in range(3)]
    late = provincial("coach", 355, 10, 5)
    in_service = provincial("business", 250, 120, 5)
    queued = provincial("business", 255, 10, 5)
    commuter = Passenger(ptype="commuter", pclass="coach", arrival_time=0.0,
                         n_bags=0, check_in_time=4, security_time=2)
    flight = provincialFlight(index=0, departure_time=360, business_seats=2, coach_seats=4)

    results = Simulation(CFG, [flight], [*coach, late, in_service, queued], iter([commuter])).run()

    assert [p.outcome for p in coach] == ["boarded"] * 3
    assert [p.t_security_start for p in coach] == [310, 310, 315]
    assert [late.outcome, in_service.outcome, queued.outcome] == ["missed"] * 3
    assert late.t_checkin_end == 365 and late.t_security_start is None
    assert queued.t_checkin_start is None
    assert (commuter.outcome, commuter.t_board) == ("boarded", 30)

    assert results["provincial_boarded"] == 3
    assert results["provincial_missed"] == 3
    assert results["provincial_missed_pct"] == 50
    assert results["refund_count"] == 2
    assert results["refund_value"] == 2000
    assert results["security_coach_mean_wait"] == pytest.approx(5 / 4)   # A 0, B 0, C 5, G 0
    assert results["commuter_mean_gate_wait"] == 24
    assert results["revenue"] == 2 * 1000 + 4 * 500 + 200
    assert results["staffing_cost"] == 4 * 35 * 168


def test_completion_at_departure_catches_flight():
    """
    Tie-break rule: a commuter finishes security exactly at 30, when the first commuter flight
    leaves. Completions run before departures, so they make that flight instead of the next one.
    """
    commuter = Passenger(ptype="commuter", pclass="coach", arrival_time=24.0,
                         n_bags=0, check_in_time=4, security_time=2)
    Simulation(CFG, [], [], iter([commuter])).run()
    assert commuter.t_security_end == 30
    assert (commuter.t_board, commuter.times_left_behind) == (30, 0)

    # Provincial passengers finishing exactly at departure also catch their flight.
    p = provincial("business", 340, 15, 5)
    flight = provincialFlight(index=0, departure_time=360, business_seats=1, coach_seats=0)
    Simulation(CFG, [flight], [p], iter([])).run()
    assert (p.t_security_end, p.outcome) == (360, "boarded")


def test_baseline_replication():
    # check_state() raises if a passenger is lost or a server is double-booked, at every event.
    r = run_replication(CFG, 0)
    assert r["provincial_boarded"] + r["provincial_missed"] == r["provincial_booked"]
    assert r["commuter_boarded"] + r["commuters_in_system_at_end"] <= r["commuter_arrivals"]
    for key, value in r.items():
        if key.endswith("_utilization"):
            assert 0 <= value <= 1, key
    assert r["profit"] == pytest.approx(
        r["revenue"] - r["refund_value"] - r["flight_cost"] - r["staffing_cost"]
    )


def test_replications_are_reproducible_and_independent():
    assert run_replication(CFG, 0) == run_replication(CFG, 0)
    assert run_replication(CFG, 0) != run_replication(CFG, 1)


def test_huge_capacity_means_no_waiting(tmp_path):
    """Extreme-condition test: with far more servers than passengers, nobody ever queues."""
    text = (CONFIG_DIR / "baseline.toml").read_text(encoding="utf-8")
    for old, new in [("business_counters = 1", "business_counters = 300"),
                     ("coach_counters = 3", "coach_counters = 300"),
                     ("max_counters = 6", "max_counters = 600"),
                     ("business_screens = 1", "business_screens = 300"),
                     ("coach_screens = 2", "coach_screens = 300")]:
        assert old in text
        text = text.replace(old, new)
    path = tmp_path / "huge.toml"
    path.write_text(text, encoding="utf-8")

    r = run_replication(load_config(path), 0)
    for key, value in r.items():
        if key.endswith(("_mean_wait", "_max_queue")) and not key.startswith("commuter"):
            assert value == 0, key
    assert r["provincial_missed"] == 0
