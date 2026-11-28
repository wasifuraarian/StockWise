"""Vehicle and Driver view.

MVC role: View. Renders the fleet data the controller passes in.
"""

from app.models.fleet import Driver, Vehicle
from app.schemas.fleet import DriverOut, VehicleOut
from app.views import bind


def render_vehicle(vehicle: Vehicle) -> dict:
    return bind(VehicleOut, vehicle)


def render_vehicles(vehicles: list[Vehicle]) -> list[dict]:
    return [render_vehicle(vehicle) for vehicle in vehicles]


def render_driver(driver: Driver) -> dict:
    return bind(DriverOut, driver)


def render_drivers(drivers: list[Driver]) -> list[dict]:
    return [render_driver(driver) for driver in drivers]
