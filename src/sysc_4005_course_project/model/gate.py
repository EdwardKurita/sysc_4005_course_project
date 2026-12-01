"""Gate and flight departure logic.

The event loop calls these functions and passes in the current time and the queues. Events at
the same time must follow the tie-break rule in docs/conceptual_model.md: security and check-in
completions run before departures.
"""

from collections import deque
from collections.abc import Iterable
from typing import TYPE_CHECKING

from .config import Config

# Only needed for type hints. A normal import would be circular once model.py imports this file.
if TYPE_CHECKING:
    from .model import Passenger


def leave_if_missed(passenger: Passenger, now: float) -> bool:
    """
    Marks a provincial passenger as missed if their flight has already left. Call this
    when check-in finishes, and only send the passenger to security if it returns False.

    Parameters:
        passenger (Passenger): passenger who just finished a service
        now (float): current time in minutes

    Returns:
        bool: True if the passenger missed their flight and leaves the airport
    """
    if passenger.ptype == "provincial" and now > passenger.departure_time:
        passenger.outcome = "missed"
        return True
    return False


def finish_security(passenger: Passenger, now: float, gate_queue: deque[Passenger]) -> None:
    """
    Handles a passenger who just finished security. Provincial passengers catch their
    flight if they finish at or before its departure time, otherwise they miss it.
    Commuters join the back of the gate queue.

    Parameters:
        passenger (Passenger): passenger who just finished security
        now (float): current time in minutes
        gate_queue (deque[Passenger]): commuters waiting to board, first in line first
    """
    passenger.t_security_end = now

    if passenger.ptype == "commuter":
        gate_queue.append(passenger)
    elif not leave_if_missed(passenger, now):
        passenger.outcome = "boarded"
        passenger.t_board = passenger.departure_time


def depart_commuter(
    gate_queue: deque[Passenger], flight_index: int, now: float, seats: int
) -> list[Passenger]:
    """
    Boards commuters in FIFO order (the order they finished security) until the flight
    is full or the queue is empty. Everyone else keeps their place for the next flight.

    Parameters:
        gate_queue (deque[Passenger]): commuters waiting to board, changed in place
        flight_index (int): index of the departing commuter flight
        now (float): departure time in minutes
        seats (int): seats on the flight

    Returns:
        list[Passenger]: passengers who boarded
    """
    boarded = [gate_queue.popleft() for _ in range(min(seats, len(gate_queue)))]
    for passenger in boarded:
        passenger.flight_index = flight_index
        passenger.departure_time = now
        passenger.t_board = now
        passenger.outcome = "boarded"

    for passenger in gate_queue:
        passenger.times_left_behind += 1

    return boarded


def depart_provincial(
    flight_index: int, queues: Iterable[deque[Passenger]]
) -> list[Passenger]:
    """
    Removes a departing flight's passengers from the queues and marks them as missed.
    Passengers being served aren't in a queue, so they finish that service first and are
    then handled by leave_if_missed() or finish_security().

    Parameters:
        flight_index (int): index of the departing provincial flight
        queues (Iterable[deque[Passenger]]): every check-in and security queue,
            changed in place

    Returns:
        list[Passenger]: passengers removed from the queues
    """
    removed = []
    for queue in queues:
        staying = []
        for passenger in queue:
            if passenger.ptype == "provincial" and passenger.flight_index == flight_index:
                passenger.outcome = "missed"
                removed.append(passenger)
            else:
                staying.append(passenger)
        queue.clear()
        queue.extend(staying)

    return removed


def refund_amount(cfg: Config, passenger: Passenger) -> float:
    """
    Refund owed to a passenger: the full ticket price if they missed their flight after
    arriving early enough to be refund-eligible, otherwise 0.

    Parameters:
        cfg (Config): configuration file
        passenger (Passenger): passenger to check

    Returns:
        float: refund in dollars
    """
    if passenger.outcome != "missed" or not passenger.refund_eligible:
        return 0
    if passenger.pclass == "business":
        return cfg.provincial.business_ticket_price
    return cfg.provincial.coach_ticket_price
