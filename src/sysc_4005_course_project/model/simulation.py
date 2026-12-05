"""Event loop: runs one replication of the airport and returns its results.

Events are kept in a heap ordered by (time, priority, sequence number). The priority puts events
at the same time in the tie-break order from docs/conceptual_model.md, and the sequence number
keeps events with the same time and priority in the order they were scheduled.
"""

import heapq
import itertools
from collections import deque
from collections.abc import Iterator

import numpy as np

from .config import Config
from .gate import depart_commuter, depart_provincial, finish_security, leave_if_missed, refund_amount
from .model import (
    Passenger,
    build_commuter,
    build_provincial_flights,
    build_provincial_passengers,
    commuter_departures,
    next_commuter_arrival,
    provincialFlight,
)
from .seeding import load_base_seed, replication_streams

# Tie-break order for events at the same time. Completions run before departures, so a
# passenger who finishes security exactly at departure time catches the flight.
SECURITY_DONE, CHECKIN_DONE, DEPARTURE, ARRIVAL, END = range(5)


class Pool:
    """The servers for one class at one station, their FIFO queue, and their statistics."""

    def __init__(self, station: str, pclass: str, servers: int):
        self.station = station          # "checkin" or "security"
        self.pclass = pclass            # "business" or "coach"
        self.servers = servers
        self.queue: deque[Passenger] = deque()
        self.busy = 0
        # Time-weighted statistics: the areas under the queue-length and busy-server curves.
        self.last_change = 0.0
        self.queue_area = 0.0
        self.busy_area = 0.0
        self.max_queue = 0
        # Waiting time of every passenger who started service here
        self.total_wait = 0.0
        self.started = 0

    def advance(self, now: float) -> None:
        """Add the time since the last change to the areas. Call before changing queue or busy."""
        elapsed = now - self.last_change
        self.queue_area += len(self.queue) * elapsed
        self.busy_area += self.busy * elapsed
        self.last_change = now


class Simulation:
    """
    One replication. Takes its inputs already built, so tests can pass in hand-made passengers.

    Parameters:
        cfg (Config): configuration file
        flights (list[provincialFlight]): provincial flights with their booked seats
        provincial (list[Passenger]): every provincial passenger, with arrival times set
        commuters (Iterator[Passenger]): commuters in arrival order. The next one is only
            taken when the previous one arrives, so commuters are created as the simulation runs.
    """

    def __init__(
        self,
        cfg: Config,
        flights: list[provincialFlight],
        provincial: list[Passenger],
        commuters: Iterator[Passenger],
    ):
        self.cfg = cfg
        self.flights = flights
        self.provincial = provincial
        self.commuters = commuters
        self.horizon = cfg.simulation.horizon_min

        self.now = 0.0
        self.events: list[tuple] = []
        self.sequence = itertools.count()

        self.checkin = {
            "business": Pool("checkin", "business", cfg.checkin.business_counters),
            "coach": Pool("checkin", "coach", cfg.checkin.coach_counters),
        }
        self.security = {
            "business": Pool("security", "business", cfg.security.business_screens),
            "coach": Pool("security", "coach", cfg.security.coach_screens),
        }
        self.pools = [*self.checkin.values(), *self.security.values()]
        self.gate_queue: deque[Passenger] = deque()

        self.arrived: list[Passenger] = []
        self.boarded = 0
        self.missed = 0
        self.commuter_flights = 0

    # ---- Event list ------------------------------------------------------------------------

    def schedule(self, time: float, priority: int, handler, *args) -> None:
        heapq.heappush(self.events, (time, priority, next(self.sequence), handler, args))

    def run(self) -> dict[str, float]:
        """Runs the replication from an empty airport to the end of the horizon."""
        for passenger in self.provincial:
            self.schedule(passenger.arrival_time, ARRIVAL, self.arrive, passenger)
        self.schedule_next_commuter()
        for index, departure in enumerate(commuter_departures(self.cfg)):
            self.schedule(departure, DEPARTURE, self.depart_commuter_flight, index)
        for flight in self.flights:
            self.schedule(flight.departure_time, DEPARTURE, self.depart_provincial_flight, flight)
        self.schedule(self.horizon, END, None)

        while True:
            time, priority, _, handler, args = heapq.heappop(self.events)
            self.now = time
            if priority == END:
                break
            handler(*args)
            self.check_state()

        self.finish()
        return self.results()

    def schedule_next_commuter(self) -> None:
        passenger = next(self.commuters, None)
        if passenger is not None and passenger.arrival_time < self.horizon:
            self.schedule(passenger.arrival_time, ARRIVAL, self.arrive, passenger)

    # ---- Servers and queues ----------------------------------------------------------------

    def start_or_queue(self, pool: Pool, passenger: Passenger) -> None:
        """Starts service right away if a server is free, otherwise joins the back of the queue."""
        pool.advance(self.now)
        if pool.busy < pool.servers:
            self.start_service(pool, passenger)
        else:
            pool.queue.append(passenger)
            pool.max_queue = max(pool.max_queue, len(pool.queue))

    def start_service(self, pool: Pool, passenger: Passenger) -> None:
        pool.busy += 1
        pool.started += 1
        if pool.station == "checkin":
            passenger.t_checkin_start = self.now
            pool.total_wait += self.now - passenger.arrival_time
            self.schedule(self.now + passenger.check_in_time, CHECKIN_DONE,
                          self.checkin_done, pool, passenger)
        else:
            passenger.t_security_start = self.now
            pool.total_wait += self.now - passenger.t_checkin_end
            self.schedule(self.now + passenger.security_time, SECURITY_DONE,
                          self.security_done, pool, passenger)

    def release(self, pool: Pool) -> None:
        """Frees a server, which immediately takes the next passenger in line if there is one."""
        pool.advance(self.now)
        pool.busy -= 1
        if pool.queue:
            self.start_service(pool, pool.queue.popleft())

    # ---- Event handlers --------------------------------------------------------------------

    def arrive(self, passenger: Passenger) -> None:
        self.arrived.append(passenger)
        if passenger.ptype == "commuter":
            self.schedule_next_commuter()
        self.start_or_queue(self.checkin[passenger.pclass], passenger)

    def checkin_done(self, pool: Pool, passenger: Passenger) -> None:
        passenger.t_checkin_end = self.now
        self.release(pool)
        if leave_if_missed(passenger, self.now):
            self.missed += 1
        else:
            self.start_or_queue(self.security[passenger.pclass], passenger)

    def security_done(self, pool: Pool, passenger: Passenger) -> None:
        self.release(pool)
        finish_security(passenger, self.now, self.gate_queue)
        if passenger.outcome == "boarded":
            self.boarded += 1
        elif passenger.outcome == "missed":
            self.missed += 1

    def depart_commuter_flight(self, index: int) -> None:
        boarded = depart_commuter(self.gate_queue, index, self.now, self.cfg.commuter.seats)
        self.boarded += len(boarded)
        self.commuter_flights += 1

    def depart_provincial_flight(self, flight: provincialFlight) -> None:
        for pool in self.pools:
            pool.advance(self.now)   # removing passengers changes the queue lengths
        removed = depart_provincial(flight.index, [pool.queue for pool in self.pools])
        self.missed += len(removed)

    # ---- Checks and results ----------------------------------------------------------------

    def check_state(self) -> None:
        """Passenger conservation and server consistency, checked after every event."""
        in_system = len(self.gate_queue) + sum(len(p.queue) + p.busy for p in self.pools)
        if len(self.arrived) != in_system + self.boarded + self.missed:
            raise RuntimeError(
                f"t={self.now}: {len(self.arrived)} arrived, but {in_system} in system + "
                f"{self.boarded} boarded + {self.missed} missed"
            )
        for pool in self.pools:
            if not 0 <= pool.busy <= pool.servers:
                raise RuntimeError(f"t={self.now}: {pool.station} {pool.pclass} busy={pool.busy}")
            if pool.queue and pool.busy < pool.servers:
                raise RuntimeError(f"t={self.now}: {pool.station} {pool.pclass} idle server with a queue")

    def finish(self) -> None:
        for pool in self.pools:
            pool.advance(self.horizon)
        # Every provincial flight has left by the end, so anyone still here has missed theirs.
        for passenger in self.arrived:
            if passenger.ptype == "provincial" and passenger.outcome == "in_system":
                passenger.outcome = "missed"

    def results(self) -> dict[str, float]:
        """Everything the assignment asks us to collect, for this one replication."""
        cfg, horizon = self.cfg, self.horizon
        results: dict[str, float] = {}

        for pool in self.pools:
            name = f"{pool.station}_{pool.pclass}"
            results[f"{name}_mean_wait"] = pool.total_wait / pool.started if pool.started else 0.0
            results[f"{name}_mean_queue"] = pool.queue_area / horizon
            results[f"{name}_max_queue"] = pool.max_queue
            results[f"{name}_utilization"] = pool.busy_area / (pool.servers * horizon)

        provincial = [p for p in self.arrived if p.ptype == "provincial"]
        missed = [p for p in provincial if p.outcome == "missed"]
        booked = sum(f.business_seats + f.coach_seats for f in self.flights)
        refunds = [refund_amount(cfg, p) for p in missed]
        results["provincial_booked"] = booked
        results["provincial_boarded"] = sum(p.outcome == "boarded" for p in provincial)
        results["provincial_missed"] = len(missed)
        results["provincial_missed_pct"] = 100 * len(missed) / booked if booked else 0.0
        results["refund_count"] = sum(amount > 0 for amount in refunds)

        commuters = [p for p in self.arrived if p.ptype == "commuter"]
        boarded = [p for p in commuters if p.outcome == "boarded"]
        results["commuter_arrivals"] = len(commuters)
        results["commuter_boarded"] = len(boarded)
        results["commuter_mean_gate_wait"] = (
            float(np.mean([p.t_board - p.t_security_end for p in boarded])) if boarded else 0.0
        )
        results["commuter_left_behind"] = sum(p.times_left_behind > 0 for p in commuters)
        results["commuters_in_system_at_end"] = sum(p.outcome == "in_system" for p in commuters)

        p = cfg.provincial
        revenue = (
            sum(f.business_seats * p.business_ticket_price + f.coach_seats * p.coach_ticket_price
                for f in self.flights)
            + len(boarded) * cfg.commuter.ticket_price
        )
        refund_value = sum(refunds)
        flight_cost = (len(self.flights) * p.flight_operating_cost
                       + self.commuter_flights * cfg.commuter.flight_operating_cost)
        counters = cfg.checkin.business_counters + cfg.checkin.coach_counters
        staffing_cost = counters * cfg.checkin.agent_wage_per_hour * horizon / 60
        staffing_ratio = staffing_cost / (revenue - refund_value)

        results["revenue"] = revenue
        results["refund_value"] = refund_value
        results["flight_cost"] = flight_cost
        results["staffing_cost"] = staffing_cost
        results["profit"] = revenue - refund_value - flight_cost - staffing_cost
        results["staffing_ratio"] = staffing_ratio
        results["staffing_within_cap"] = staffing_ratio <= cfg.finance.staffing_cap_fraction
        return results


def run_replication(cfg: Config, replication: int, base_seed: int | None = None) -> dict[str, float]:
    """
    Builds the inputs for one replication from its random streams, then runs it.

    Parameters:
        cfg (Config): configuration file
        replication (int): replication number, which picks the random streams
        base_seed (int | None): defaults to the seed in seeds/seeds.txt

    Returns:
        dict[str, float]: the replication's results, one value per measure
    """
    seed = load_base_seed() if base_seed is None else base_seed
    streams = replication_streams(seed, replication)
    flights = build_provincial_flights(cfg, streams["provincial_occupancy"])
    provincial = build_provincial_passengers(cfg, streams, flights)

    def commuters() -> Iterator[Passenger]:
        time = 0.0
        while True:
            time = next_commuter_arrival(cfg, streams["commuter_arrivals"], time)
            yield build_commuter(cfg, streams, time)

    return Simulation(cfg, flights, provincial, commuters()).run()
