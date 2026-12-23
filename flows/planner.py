"""Deterministic capacity-aware fleet assignment and route improvement."""

from __future__ import annotations

from dataclasses import dataclass
import math

from .models import DeliveryStop, PlanningProblem, Vehicle

EARTH_RADIUS_KM = 6371.0088
_IMPROVEMENT_EPSILON_KM = 1e-9


class PlanningError(RuntimeError):
    """Raised when the workload cannot be assigned to the available fleet."""


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance between two latitude/longitude points."""
    values = (lat1, lon1, lat2, lon2)
    try:
        valid = all(
            not isinstance(value, bool)
            and isinstance(value, (int, float))
            and math.isfinite(float(value))
            for value in values
        )
    except (OverflowError, ValueError):
        valid = False
    if not valid:
        raise ValueError("coordinates must be finite numbers")
    if not -90 <= lat1 <= 90 or not -90 <= lat2 <= 90:
        raise ValueError("latitude must be between -90 and 90")
    if not -180 <= lon1 <= 180 or not -180 <= lon2 <= 180:
        raise ValueError("longitude must be between -180 and 180")

    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    haversine = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    central_angle = 2 * math.atan2(math.sqrt(haversine), math.sqrt(max(0.0, 1.0 - haversine)))
    return EARTH_RADIUS_KM * central_angle


def _distance_between(first: Vehicle | DeliveryStop, second: Vehicle | DeliveryStop) -> float:
    return haversine_km(first.latitude, first.longitude, second.latitude, second.longitude)


def _route_distance(vehicle: Vehicle, route: list[DeliveryStop]) -> float:
    if not route:
        return 0.0
    distance = _distance_between(vehicle, route[0])
    distance += sum(_distance_between(route[index], route[index + 1]) for index in range(len(route) - 1))
    distance += _distance_between(route[-1], vehicle)
    return distance


def _insertion_cost(vehicle: Vehicle, route: list[DeliveryStop], stop: DeliveryStop, position: int) -> float:
    previous: Vehicle | DeliveryStop = vehicle if position == 0 else route[position - 1]
    following: Vehicle | DeliveryStop = vehicle if position == len(route) else route[position]
    return _distance_between(previous, stop) + _distance_between(stop, following) - _distance_between(previous, following)


def _improve_two_opt(vehicle: Vehicle, route: list[DeliveryStop]) -> list[DeliveryStop]:
    """Apply deterministic 2-opt reversals until no improving edge swap remains."""
    improved = True
    while improved and len(route) >= 3:
        improved = False
        for start in range(len(route) - 1):
            before: Vehicle | DeliveryStop = vehicle if start == 0 else route[start - 1]
            first = route[start]
            for end in range(start + 1, len(route)):
                last = route[end]
                after: Vehicle | DeliveryStop = vehicle if end == len(route) - 1 else route[end + 1]
                old_edges = _distance_between(before, first) + _distance_between(last, after)
                new_edges = _distance_between(before, last) + _distance_between(first, after)
                if new_edges + _IMPROVEMENT_EPSILON_KM < old_edges:
                    route[start : end + 1] = reversed(route[start : end + 1])
                    improved = True
                    break
            if improved:
                break
    return route


@dataclass(frozen=True, slots=True)
class VehicleRoute:
    vehicle_id: str
    stop_ids: tuple[str, ...]
    load_kg: float
    capacity_kg: float
    utilization_pct: float
    distance_km: float


@dataclass(frozen=True, slots=True)
class FleetPlan:
    routes: tuple[VehicleRoute, ...]
    stops_assigned: int
    total_load_kg: float
    total_distance_km: float

    def to_dict(self) -> dict[str, object]:
        """Return a stable JSON-ready representation with rounded metrics."""
        return {
            "summary": {
                "vehicles_total": len(self.routes),
                "vehicles_used": sum(bool(route.stop_ids) for route in self.routes),
                "stops_assigned": self.stops_assigned,
                "total_load_kg": round(self.total_load_kg, 3),
                "total_distance_km": round(self.total_distance_km, 3),
            },
            "routes": [
                {
                    "vehicle_id": route.vehicle_id,
                    "stop_ids": list(route.stop_ids),
                    "load_kg": round(route.load_kg, 3),
                    "capacity_kg": round(route.capacity_kg, 3),
                    "utilization_pct": round(route.utilization_pct, 2),
                    "distance_km": round(route.distance_km, 3),
                }
                for route in self.routes
            ],
        }


def plan_fleet(problem: PlanningProblem) -> FleetPlan:
    """Assign every stop within vehicle capacity and reduce route distance.

    The planner uses best-fit-decreasing capacity assignment. For each stop,
    it selects the feasible vehicle with the least remaining capacity after
    assignment, then the smallest marginal route distance. Stops are inserted
    at their cheapest route position and each route receives a 2-opt pass.
    This is a deterministic heuristic, not an exact global optimizer.
    """
    vehicles = sorted(problem.vehicles, key=lambda vehicle: vehicle.id)
    stops = sorted(problem.stops, key=lambda stop: (-stop.demand_kg, stop.id))
    assigned: dict[str, list[DeliveryStop]] = {vehicle.id: [] for vehicle in vehicles}
    loads: dict[str, float] = {vehicle.id: 0.0 for vehicle in vehicles}
    for stop in stops:
        candidates: list[tuple[float, float, str, int]] = []
        for vehicle in vehicles:
            remaining = vehicle.capacity_kg - loads[vehicle.id]
            if stop.demand_kg > remaining + _IMPROVEMENT_EPSILON_KM:
                continue
            route = assigned[vehicle.id]
            for position in range(len(route) + 1):
                added_distance = _insertion_cost(vehicle, route, stop, position)
                remaining_after = remaining - stop.demand_kg
                candidates.append((remaining_after, added_distance, vehicle.id, position))

        if not candidates:
            largest_capacity = max(vehicle.capacity_kg for vehicle in vehicles)
            if stop.demand_kg > largest_capacity:
                reason = f"stop '{stop.id}' requires {stop.demand_kg:g} kg, above every vehicle's capacity"
            else:
                reason = f"no remaining vehicle capacity can accept stop '{stop.id}' ({stop.demand_kg:g} kg)"
            raise PlanningError(reason)

        _, _, vehicle_id, position = min(candidates)
        assigned[vehicle_id].insert(position, stop)
        loads[vehicle_id] += stop.demand_kg

    route_results: list[VehicleRoute] = []
    for vehicle in vehicles:
        route = _improve_two_opt(vehicle, assigned[vehicle.id])
        load = loads[vehicle.id]
        distance = _route_distance(vehicle, route)
        route_results.append(
            VehicleRoute(
                vehicle_id=vehicle.id,
                stop_ids=tuple(stop.id for stop in route),
                load_kg=load,
                capacity_kg=vehicle.capacity_kg,
                utilization_pct=(load / vehicle.capacity_kg) * 100,
                distance_km=distance,
            )
        )

    return FleetPlan(
        routes=tuple(route_results),
        stops_assigned=len(problem.stops),
        total_load_kg=sum(loads.values()),
        total_distance_km=sum(route.distance_km for route in route_results),
    )
