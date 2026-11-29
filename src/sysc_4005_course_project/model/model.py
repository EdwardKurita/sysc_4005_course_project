from dataclasses import dataclass
import numpy as np
from .config import *
from .random_generation import draw_occupancy
from .seeding import *

@dataclass
class provincialFlight:
    index: int
    departure_time: float
    business_seats: int
    coach_seats: int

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
    
    departures = list(range(int(start), int(stop), int(interval)))
    
    flights = []
    for i, flight in enumerate(departures):
        occupied_business_seats = draw_occupancy(rng, cfg.provincial.business_seats, cfg.provincial.business_occupancy)
        occupied_coach_seats = draw_occupancy(rng, cfg.provincial.coach_seats, cfg.provincial.coach_occupancy)

        flights.append(provincialFlight(i, flight, occupied_business_seats, occupied_coach_seats))

    return flights

def model():
    rng = np.random.default_rng(load_base_seed())
    cfg = load_config()

    for item in commuter_departures(cfg):
        print(item)

    print("\n")

    for item in build_provincial_flights(cfg, rng):
        print(item)