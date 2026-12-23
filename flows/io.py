"""Bounded, strict JSON input loading for FLOWS workloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import DeliveryStop, PlanningProblem, ValidationError, Vehicle

MAX_INPUT_BYTES = 5 * 1024 * 1024
MAX_VEHICLES = 100
MAX_STOPS = 1000
MAX_JSON_DEPTH = 100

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


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object while rejecting ambiguous repeated keys."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError(f"JSON object contains duplicate key '{key}'.")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    """Reject JavaScript-style NaN and Infinity tokens outside JSON."""
    raise ValidationError(f"JSON value '{value}' is not permitted; use a finite number.")


def _validate_json_depth(raw: str) -> None:
    """Bound nested JSON containers without counting delimiters inside strings."""
    depth = 0
    in_string = False
    escaped = False
    for character in raw:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue

        if character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValidationError(
                    f"JSON nesting exceeds the supported limit of {MAX_JSON_DEPTH} levels."
                )
        elif character in "]}" and depth > 0:
            depth -= 1


def problem_from_dict(payload: Any) -> PlanningProblem:
    root = _object(payload, "input", _ROOT_FIELDS)
    vehicles_data = root["vehicles"]
    stops_data = root["stops"]
    if not isinstance(vehicles_data, list):
        raise ValidationError("vehicles must be a JSON array.")
    if not isinstance(stops_data, list):
        raise ValidationError("stops must be a JSON array.")
    if len(vehicles_data) > MAX_VEHICLES:
        raise ValidationError(f"vehicles cannot contain more than {MAX_VEHICLES} entries.")
    if len(stops_data) > MAX_STOPS:
        raise ValidationError(f"stops cannot contain more than {MAX_STOPS} entries.")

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
    """Read at most the configured input limit and parse strict UTF-8 JSON."""
    try:
        with path.open("rb") as source:
            raw_bytes = source.read(MAX_INPUT_BYTES + 1)
    except OSError:
        raise

    if len(raw_bytes) > MAX_INPUT_BYTES:
        raise ValidationError(f"input file exceeds the {MAX_INPUT_BYTES}-byte size limit.")
    try:
        raw = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError(f"input file '{path}' is not valid UTF-8.") from exc

    _validate_json_depth(raw)
    try:
        payload = json.loads(
            raw,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (json.JSONDecodeError, ValidationError):
        raise
    except RecursionError as exc:
        raise ValidationError("JSON nesting exceeds the supported parser limit.") from exc
    except ValueError as exc:
        raise ValidationError("JSON contains a numeric value outside the supported parser range.") from exc
    return problem_from_dict(payload)
