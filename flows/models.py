"""Validated domain models for the fleet planning engine."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any


class ValidationError(ValueError):
    """Raised when fleet or delivery input is invalid."""


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a non-empty string.")
    if value != value.strip():
        raise ValidationError(f"{field} must not contain leading or trailing whitespace.")
    return value


def _number(
    value: Any,
    field: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field} must be a number.")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValidationError(f"{field} must be a finite number.") from exc
    if not math.isfinite(number):
        raise ValidationError(f"{field} must be finite.")
    if minimum is not None and number < minimum:
        raise ValidationError(f"{field} must be at least {minimum:g}.")
    if maximum is not None and number > maximum:
        raise ValidationError(f"{field} must be at most {maximum:g}.")
    return number


@dataclass(frozen=True, slots=True)
class Vehicle:
    """A vehicle and the coordinates of its starting depot."""

    id: str
    capacity_kg: float
    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        _identifier(self.id, "vehicle.id")
        _number(self.capacity_kg, "vehicle.capacity_kg", minimum=0.000001)
        _number(self.latitude, "vehicle.latitude", minimum=-90, maximum=90)
        _number(self.longitude, "vehicle.longitude", minimum=-180, maximum=180)


@dataclass(frozen=True, slots=True)
class DeliveryStop:
    """A delivery location and the payload required at that location."""

    id: str
    demand_kg: float
    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        _identifier(self.id, "stop.id")
        _number(self.demand_kg, "stop.demand_kg", minimum=0.000001)
        _number(self.latitude, "stop.latitude", minimum=-90, maximum=90)
        _number(self.longitude, "stop.longitude", minimum=-180, maximum=180)


@dataclass(frozen=True, slots=True)
class PlanningProblem:
    """A complete, immutable fleet and delivery workload."""

    vehicles: tuple[Vehicle, ...]
    stops: tuple[DeliveryStop, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.vehicles, tuple) or not self.vehicles:
            raise ValidationError("vehicles must be a non-empty tuple.")
        if not isinstance(self.stops, tuple):
            raise ValidationError("stops must be a tuple.")
        if any(not isinstance(vehicle, Vehicle) for vehicle in self.vehicles):
            raise ValidationError("vehicles must contain only Vehicle instances.")
        if any(not isinstance(stop, DeliveryStop) for stop in self.stops):
            raise ValidationError("stops must contain only DeliveryStop instances.")

        vehicle_ids = [vehicle.id for vehicle in self.vehicles]
        stop_ids = [stop.id for stop in self.stops]
        if len(vehicle_ids) != len(set(vehicle_ids)):
            raise ValidationError("vehicle IDs must be unique.")
        if len(stop_ids) != len(set(stop_ids)):
            raise ValidationError("stop IDs must be unique.")
