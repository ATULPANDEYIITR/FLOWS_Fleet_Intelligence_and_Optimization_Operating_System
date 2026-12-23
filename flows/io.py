"""Input loading and schema validation for FLOWS JSON workloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import DeliveryStop, PlanningProblem, ValidationError, Vehicle

_ROOT_FIELDS = {"vehicles", "stops"}
_VEHICLE_FIELDS = {"id", "capacity_kg", "latitude", "longitude"}
_STOP_FIELDS = {"id", "demand_kg", "latitude", "longitude"}


def _object(value: Any, field: str, expected_fields: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(f"{field} must be a JSON object.")
    missing = expected_fields - value.keys()
    extra = value.keys() - expected_fields
    if missing:
        raise ValidationError(f"{field} is missing required field(s): {', '.join(sorted(missing))}.")
    if extra:
        raise ValidationError(f"{field} contains unsupported field(s): {', '.join(sorted(extra))}.")
    return value


def problem_from_dict(payload: Any) -> PlanningProblem:
    root = _object(payload, "input", _ROOT_FIELDS)
    vehicles_data = root["vehicles"]
    stops_data = root["stops"]
    if not isinstance(vehicles_data, list):
        raise ValidationError("vehicles must be a JSON array.")
    if not isinstance(stops_data, list):
        raise ValidationError("stops must be a JSON array.")

    vehicles: list[Vehicle] = []
    for index, value in enumerate(vehicles_data):
        item = _object(value, f"vehicles[{index}]", _VEHICLE_FIELDS)
        vehicles.append(Vehicle(**item))

    stops: list[DeliveryStop] = []
    for index, value in enumerate(stops_data):
        item = _object(value, f"stops[{index}]", _STOP_FIELDS)
        stops.append(DeliveryStop(**item))

    return PlanningProblem(vehicles=tuple(vehicles), stops=tuple(stops))


def load_problem(path: Path) -> PlanningProblem:
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError(f"input file '{path}' is not valid UTF-8.") from exc
    payload = json.loads(raw)
    return problem_from_dict(payload)
