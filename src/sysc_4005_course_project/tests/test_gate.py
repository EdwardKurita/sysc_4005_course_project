from collections import deque

import pytest

from sysc_4005_course_project.model.config import load_config
from sysc_4005_course_project.model.gate import (
    depart_commuter,
    depart_provincial,
    finish_security,
    leave_if_missed,
    refund_amount,
)
from sysc_4005_course_project.model.model import Passenger

CFG = load_config()


# Service times don't matter here: gate.py only looks at times passed to it.
SERVICE = {"n_bags": 0, "check_in_time": 5.0, "security_time": 3.0}


def commuter() -> Passenger:
    return Passenger(ptype="commuter", pclass="coach", arrival_time=0.0, **SERVICE)


def provincial(flight_index=0, departure_time=360.0, pclass="coach", lead_time=75.0) -> Passenger:
    return Passenger(
        ptype="provincial",
        pclass=pclass,
        arrival_time=departure_time - lead_time,
        flight_index=flight_index,
        departure_time=departure_time,
        lead_time=lead_time,
        refund_eligible=lead_time >= CFG.provincial.refund_min_lead_min,
        **SERVICE,
    )


@pytest.mark.parametrize(
    ("finish_time", "outcome", "board_time"),
    [
        (359.9, "boarded", 360.0),
        (360.0, "boarded", 360.0),     # exactly at departure still catches the flight
        (360.1, "missed", None),
    ],
)
def test_provincial_catches_flight_only_by_departure(finish_time, outcome, board_time):
    p, gate_queue = provincial(), deque()
    finish_security(p, finish_time, gate_queue)
    assert (p.outcome, p.t_board, p.t_security_end) == (outcome, board_time, finish_time)
    assert not gate_queue


def test_leave_if_missed_after_checkin():
    on_time, late, c = provincial(), provincial(), commuter()
    assert not leave_if_missed(on_time, 360.0)
    assert leave_if_missed(late, 360.1)
    assert not leave_if_missed(c, 360.1)     # commuters can't miss a flight
    assert [p.outcome for p in (on_time, late, c)] == ["in_system", "missed", "in_system"]


def test_commuters_board_in_order_and_wait_for_the_next_flight():
    # 85 commuters and 40 seats: flights should board 40, 40, then 5.
    passengers = [commuter() for _ in range(85)]
    gate_queue = deque()
    for i, p in enumerate(passengers):
        finish_security(p, i * 0.1, gate_queue)

    flights = [
        depart_commuter(gate_queue, index, departure, CFG.commuter.seats)
        for index, departure in enumerate([30, 90, 150])
    ]

    assert [len(boarded) for boarded in flights] == [40, 40, 5]
    # Compare identity: two commuters with the same values would count as equal.
    in_boarding_order = [p for boarded in flights for p in boarded]
    assert all(a is b for a, b in zip(in_boarding_order, passengers, strict=True))
    assert [p.times_left_behind for p in passengers] == [0] * 40 + [1] * 40 + [2] * 5
    assert [p.t_board for p in passengers] == [30] * 40 + [90] * 40 + [150] * 5
    assert [p.flight_index for p in passengers] == [0] * 40 + [1] * 40 + [2] * 5
    assert all(p.outcome == "boarded" for p in passengers)
    assert not gate_queue


def test_commuter_flight_can_leave_empty():
    assert depart_commuter(deque(), 0, 30, CFG.commuter.seats) == []


def test_provincial_departure_removes_only_its_own_passengers():
    departing = [provincial(flight_index=0) for _ in range(3)]
    next_flight = provincial(flight_index=1, departure_time=720.0)
    c1, c2 = commuter(), commuter()
    c2.flight_index = 0     # commuter and provincial flights use the same index numbers
    checkin = deque([departing[0], c1, departing[1], next_flight])
    security = deque([c2, departing[2]])

    removed = depart_provincial(0, [checkin, security])

    assert len(removed) == 3
    assert all(a is b for a, b in zip(removed, departing, strict=True))
    assert all(p.outcome == "missed" for p in departing)
    # Everyone else keeps their place in line.
    assert checkin[0] is c1 and checkin[1] is next_flight and len(checkin) == 2
    assert security[0] is c2 and len(security) == 1
    assert all(p.outcome == "in_system" for p in (c1, c2, next_flight))


@pytest.mark.parametrize(
    ("pclass", "lead_time", "outcome", "refund"),
    [
        ("business", 90.0, "missed", 1000),     # exactly 90 minutes qualifies
        ("coach", 95.0, "missed", 500),
        ("coach", 89.9, "missed", 0),
        ("business", 95.0, "boarded", 0),
        ("coach", 95.0, "in_system", 0),
    ],
)
def test_refunds(pclass, lead_time, outcome, refund):
    p = provincial(pclass=pclass, lead_time=lead_time)
    p.outcome = outcome
    assert refund_amount(CFG, p) == refund
