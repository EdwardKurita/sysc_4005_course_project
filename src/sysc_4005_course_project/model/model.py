from dataclasses import dataclass
import numpy as np
from .config import *
from .random_generation import draw_bags, draw_exponential, draw_occupancy, draw_truncated_normal, draw_check_in_time
from .seeding import *

@dataclass
class provincialFlight:
    index: int
    departure_time: float
    business_seats: int
    coach_seats: int

@dataclass
class Passenger:
    ptype: str                           # "commuter" or "provincial"
    pclass: str                          # "business" or "coach"
    arrival_time: float
    # Provincial: set at booking. Commuter: set when they board
    n_bags: int
    check_in_time: float
    security_time: float
    # Provincial only
    flight_index: int | None = None
    departure_time: float | None = None
    # Provincial only
    lead_time: float | None = None
    refund_eligible: bool = False
    # Set at the gate
    t_security_end: float | None = None
    t_board: float | None = None
    times_left_behind: int = 0           # commuter only
    outcome: str = "in_system"           # becomes "boarded" or "missed"


# Helper function for building service time
def draw_passenger_service(cfg: Config, rngs: dict[str, np.random.Generator], ptype: str) -> tuple[int, float]:
    n_bags = draw_bags(rngs["bags"], cfg.bags[ptype])
    check_in_time = draw_check_in_time(rngs["checkin_service"], n_bags, cfg.checkin.boarding_pass_mean_min, cfg.checkin.per_bag_mean_min, cfg.checkin.other_delay_mean_min)
    security_time = draw_exponential(rngs["security_service"], cfg.security.screening_mean_min)
    return n_bags, check_in_time, security_time


def commuter_departures(cfg: Config) -> list[int]:
    """
    Creates a list of all times that commuter flights depart in minutes.
    Starts from the time of the first flight and goes to cfg.simulation.horizon_min 
    (minutes of simulation) on interval the set config interval

    Parameters:
        cfg (Config): configuration file

    Returns:
        list[int]: list of each minute of each departure
    """
    start = cfg.commuter.first_departure_min
    stop = cfg.simulation.horizon_min
    interval = cfg.commuter.departure_interval_min

    return list(range(int(start), int(stop), int(interval)))

def build_provincial_flights(cfg: Config, rng: np.random.Generator) -> list[provincialFlight]:
    """
    Creates a list of all times that provincial flights depart in minutes
    along with the amount of booked seats in business and coach. Same 
    method for generating flight times as in the previous function, but with
    the provincial config instead

    Parameters:
        cfg (Config): configuration file

    Returns:
        list[provincialFlight]: list of flight objects
    """
    start = cfg.provincial.first_departure_min
    stop = cfg.simulation.horizon_min
    interval = cfg.provincial.departure_interval_min
    
    # + 1 because range() excludes its end value, and the flight at the horizon is included
    departures = list(range(int(start), int(stop) + 1, int(interval)))

    flights = []
    for i, flight in enumerate(departures):
        occupied_business_seats = draw_occupancy(rng, cfg.provincial.business_seats, cfg.provincial.business_occupancy)
        occupied_coach_seats = draw_occupancy(rng, cfg.provincial.coach_seats, cfg.provincial.coach_occupancy)

        flights.append(provincialFlight(i, flight, occupied_business_seats, occupied_coach_seats))

    return flights

def next_commuter_arrival(cfg: Config, rng: np.random.Generator, now: float) -> float:
    """
    Time of the next commuter arrival after `now`. Arrivals are a Poisson process,
    so the gaps between them are exponential with mean 60 / (rate per hour) minutes.

    Parameters:
        cfg (Config): configuration file
        rng (np.random.Generator): the "commuter_arrivals" stream
        now (float): current time in minutes

    Returns:
        float: time of the next arrival, which may be past the horizon
    """
    return now + draw_exponential(rng, 60 / cfg.commuter.arrival_rate_per_hour)

def build_provincial_passengers(
    cfg: Config, rngs, flights: list[provincialFlight]
) -> list[Passenger]:
    """
    Creates one passenger for every booked provincial seat. Each passenger arrives
    at (departure time - lead time), with their own truncated-normal lead time.

    Parameters:
        cfg (Config): configuration file
        rng (np.random.Generator): the "provincial_lead_time" stream
        flights (list[provincialFlight]): flights with their booked seats

    Returns:
        list[Passenger]: passengers grouped by flight, not sorted by arrival time
    """
    lead = cfg.provincial.lead_time

    passengers = []
    for flight in flights:
        classes = ["business"] * flight.business_seats + ["coach"] * flight.coach_seats
        for pclass in classes:
            lead_time = draw_truncated_normal(
                rngs["provincial_lead_time"], lead.mean, lead.variance, lead.min_minutes, lead.max_minutes
            )
            n_bags, check_in_time, security_time = draw_passenger_service(cfg, rngs, "provincial")
            passengers.append(Passenger(
                ptype="provincial",
                pclass=pclass,
                arrival_time=flight.departure_time - lead_time,
                n_bags = n_bags,
                check_in_time = check_in_time,
                security_time = security_time,
                flight_index=flight.index,
                departure_time=flight.departure_time,
                lead_time=lead_time,
                refund_eligible=lead_time >= cfg.provincial.refund_min_lead_min,
            ))

    return passengers

def build_commuter(cfg: Config, rngs, arrival_time: float) -> Passenger:
    n_bags, check_in_time, security_time = draw_passenger_service(cfg, rngs, "commuter")
    return Passenger(
        ptype="commuter",
        pclass="coach",
        arrival_time=arrival_time,
        n_bags=n_bags,
        check_in_time=check_in_time,
        security_time=security_time
    )

def model(replication: int = 0):
    cfg = load_config()
    streams = replication_streams(load_base_seed(), replication)

    print(f"\nCommuter Flights:{len(commuter_departures(cfg))}")

    flights = build_provincial_flights(cfg, streams["provincial_occupancy"])
    print(f"\nProvincial Flights: {len(flights)}")

    passengers = build_provincial_passengers(cfg, streams, flights)
    print(f"\nProvincial passengers: {len(passengers)}")
    print(f"\nFirst Provincial: {passengers[0]}")
    print(f"\nLast Provincial: {passengers[-1]}")

    commuters = []
    arrival = next_commuter_arrival(cfg, streams["commuter_arrivals"], 0.0)
    while arrival < cfg.simulation.horizon_min:
        commuters.append(build_commuter(cfg, streams, arrival))
        arrival = next_commuter_arrival(cfg, streams["commuter_arrivals"], arrival)
    print(f"\nCommuter arrivals: {len(commuters)}")
    print(f"\nFirst Commuter: {commuters[0]}")
    print(f"\nLast Commuter: {commuters[-1]}")