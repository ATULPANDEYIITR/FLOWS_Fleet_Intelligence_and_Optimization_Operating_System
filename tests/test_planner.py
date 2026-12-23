"""Unit tests for validation, capacity assignment, and route planning."""

import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from flows.io import MAX_INPUT_BYTES, MAX_STOPS, MAX_VEHICLES, load_problem, problem_from_dict
from flows.models import DeliveryStop, PlanningProblem, ValidationError, Vehicle
from flows.planner import (
    MAX_TWO_OPT_EVALUATIONS_PER_ROUTE,
    PlanningError,
    _improve_two_opt,
    _route_distance,
    haversine_km,
    plan_fleet,
  )


def make_vehicle(identifier="V-1", capacity=100.0, latitude=0.0, longitude=0.0):
    return Vehicle(identifier, capacity, latitude, longitude)


def make_stop(identifier, demand=10.0, latitude=0.0, longitude=0.1):
    return DeliveryStop(identifier, demand, latitude, longitude)


class DistanceTests(unittest.TestCase):
    def test_same_point_has_zero_distance(self):
        self.assertEqual(haversine_km(0, 0, 0, 0), 0.0)

    def test_one_degree_at_equator_is_about_111_2_km(self):
        self.assertAlmostEqual(haversine_km(0, 0, 0, 1), 111.195, delta=0.02)

    def test_invalid_coordinate_is_rejected(self):
        with self.assertRaises(ValueError):
            haversine_km(91, 0, 0, 0)

    def test_non_finite_coordinate_is_rejected(self):
        with self.assertRaises(ValueError):
            haversine_km(0, 0, math.inf, 0)

    def test_oversized_integer_coordinate_is_rejected(self):
        with self.assertRaises(ValueError):
            haversine_km(0, 0, 10**1000, 0)

    def test_antimeridian_uses_shortest_longitude_arc(self):
        self.assertAlmostEqual(haversine_km(0, 179, 0, -179), 222.39, delta=0.1)

    def test_antipodal_points_are_half_a_circumference_apart(self):
        self.assertAlmostEqual(haversine_km(0, 0, 0, 180), math.pi * 6371.0088, places=6)


class ValidationTests(unittest.TestCase):
    def test_vehicle_requires_positive_capacity(self):
        with self.assertRaisesRegex(ValidationError, "capacity_kg"):
            make_vehicle(capacity=0)

    def test_boolean_is_not_accepted_as_a_number(self):
        with self.assertRaisesRegex(ValidationError, "capacity_kg"):
            make_vehicle(capacity=True)

    def test_latitude_must_be_in_range(self):
        with self.assertRaisesRegex(ValidationError, "latitude"):
            make_vehicle(latitude=90.1)

    def test_duplicate_vehicle_ids_are_rejected(self):
        with self.assertRaisesRegex(ValidationError, "vehicle IDs"):
            PlanningProblem((make_vehicle(), make_vehicle()), ())

    def test_duplicate_stop_ids_are_rejected(self):
        with self.assertRaisesRegex(ValidationError, "stop IDs"):
            PlanningProblem((make_vehicle(),), (make_stop("S-1"), make_stop("S-1")))

    def test_unknown_input_fields_are_rejected(self):
        payload = {
            "vehicles": [{"id": "V1", "capacity_kg": 10, "latitude": 0, "longitude": 0, "secret": "x"}],
            "stops": [],
        }
        with self.assertRaisesRegex(ValidationError, "unsupported field"):
            problem_from_dict(payload)

    def test_empty_vehicle_list_is_rejected(self):
        with self.assertRaisesRegex(ValidationError, "non-empty tuple"):
            problem_from_dict({"vehicles": [], "stops": []})

    def test_planning_problem_rejects_mutable_vehicle_collection(self):
        with self.assertRaisesRegex(ValidationError, "non-empty tuple"):
            PlanningProblem([make_vehicle()], ())

    def test_planning_problem_rejects_invalid_stop_instances(self):
        with self.assertRaisesRegex(ValidationError, "DeliveryStop instances"):
            PlanningProblem((make_vehicle(),), (object(),))


class PlanningTests(unittest.TestCase):
    def test_every_stop_is_assigned_once(self):
        problem = PlanningProblem(
            (make_vehicle("V1", 20), make_vehicle("V2", 20, longitude=1)),
            (make_stop("S1", 10), make_stop("S2", 10, longitude=1.1), make_stop("S3", 10, longitude=0.1)),
        )
        result = plan_fleet(problem)
        assigned = [stop_id for route in result.routes for stop_id in route.stop_ids]
        self.assertCountEqual(assigned, ["S1", "S2", "S3"])
        self.assertEqual(len(assigned), len(set(assigned)))

    def test_floating_point_rounding_at_exact_capacity_is_safe(self):
        problem = PlanningProblem(
            (make_vehicle(capacity=0.3),),
            (make_stop("S1", 0.1), make_stop("S2", 0.2, longitude=0.2)),
        )
        route = plan_fleet(problem).routes[0]
        self.assertEqual(route.load_kg, route.capacity_kg)
        self.assertLessEqual(route.load_kg, route.capacity_kg)

    def test_vehicle_load_never_exceeds_capacity(self):
        problem = PlanningProblem(
            (make_vehicle("V1", 15), make_vehicle("V2", 15, longitude=1)),
            (make_stop("S1", 10), make_stop("S2", 10, longitude=1.1), make_stop("S3", 5)),
        )
        for route in plan_fleet(problem).routes:
            self.assertLessEqual(route.load_kg, route.capacity_kg)

    def test_best_fit_decreasing_packs_capacity_deterministically(self):
        problem = PlanningProblem(
            (make_vehicle("V1", 10), make_vehicle("V2", 10, longitude=1)),
            (make_stop("S1", 6), make_stop("S2", 6, longitude=1.1), make_stop("S3", 4), make_stop("S4", 4, longitude=1.2)),
        )
        first = plan_fleet(problem).to_dict()
        second = plan_fleet(problem).to_dict()
        self.assertEqual(first, second)
        self.assertEqual(first["summary"]["stops_assigned"], 4)

    def test_route_cost_is_evaluated_only_for_best_fit_vehicles(self):
        from flows.planner import _insertion_cost

        problem = PlanningProblem(
            tuple(
                make_vehicle(f"V{index}", capacity, longitude=float(index))
                for index, capacity in enumerate((10, 11, 12, 13))
            ),
            (make_stop("S1", 4),),
        )
        with patch("flows.planner._insertion_cost", wraps=_insertion_cost) as insertion_cost:
            result = plan_fleet(problem)

        self.assertEqual(insertion_cost.call_count, 1)
        self.assertEqual(result.routes[0].vehicle_id, "V0")
        self.assertEqual(result.routes[0].stop_ids, ("S1",))

    def test_equal_best_fit_vehicles_keep_vehicle_id_tiebreak(self):
        problem = PlanningProblem(
            (make_vehicle("V2", 10), make_vehicle("V1", 10)),
            (make_stop("S1", 4),),
        )
        result = plan_fleet(problem)
        assigned = [route.vehicle_id for route in result.routes if route.stop_ids]
        self.assertEqual(assigned, ["V1"])

    def test_seeded_workloads_preserve_capacity_and_assignment_invariants(self):
        import random

        generator = random.Random(20261223)
        for scenario in range(8):
            vehicles = tuple(
                make_vehicle(
                    f"V{index:02d}",
                    100,
                    latitude=generator.uniform(-2, 2),
                    longitude=generator.uniform(-2, 2),
                )
                for index in range(5)
            )
            stops = tuple(
                make_stop(
                    f"S{index:03d}",
                    generator.uniform(1, 5),
                    latitude=generator.uniform(-2, 2),
                    longitude=generator.uniform(-2, 2),
                )
                for index in range(40)
            )
            problem = PlanningProblem(vehicles, stops)
            first = plan_fleet(problem)
            second = plan_fleet(problem)
            self.assertEqual(first.to_dict(), second.to_dict(), f"scenario {scenario}")
            assigned_ids = [stop_id for route in first.routes for stop_id in route.stop_ids]
            self.assertCountEqual(assigned_ids, [stop.id for stop in stops], f"scenario {scenario}")
            self.assertEqual(len(assigned_ids), len(set(assigned_ids)), f"scenario {scenario}")
            for route in first.routes:
                self.assertLessEqual(route.load_kg, route.capacity_kg, f"scenario {scenario}")
                self.assertTrue(math.isfinite(route.distance_km), f"scenario {scenario}")

    def test_stop_larger_than_every_vehicle_is_rejected(self):
        problem = PlanningProblem((make_vehicle(capacity=5),), (make_stop("S1", 6),))
        with self.assertRaisesRegex(PlanningError, "above every vehicle"):
            plan_fleet(problem)

    def test_overall_capacity_shortfall_is_rejected(self):
        problem = PlanningProblem((make_vehicle(capacity=5),), (make_stop("S1", 4), make_stop("S2", 2)))
        with self.assertRaises(PlanningError):
            plan_fleet(problem)

    def test_aggregate_payload_overflow_returns_planning_error(self):
        vehicles = (
            make_vehicle("V1", 1.5e308),
            make_vehicle("V2", 1.5e308, longitude=1),
        )
        stops = (
            make_stop("S1", 1.5e308, longitude=0),
            make_stop("S2", 1.5e308, longitude=1),
        )
        with self.assertRaisesRegex(PlanningError, "aggregate assigned payload"):
            plan_fleet(PlanningProblem(vehicles, stops))

    def test_two_opt_reduces_a_crossing_route(self):
        vehicle = make_vehicle(latitude=0, longitude=0)
        route = [
            make_stop("NW", latitude=0.5, longitude=-0.5),
            make_stop("SE", latitude=-0.5, longitude=0.5),
            make_stop("NE", latitude=0.5, longitude=0.5),
            make_stop("SW", latitude=-0.5, longitude=-0.5),
        ]
        initial_distance = _route_distance(vehicle, route)
        improved = _improve_two_opt(vehicle, route.copy())
        self.assertLess(_route_distance(vehicle, improved), initial_distance)

    def test_two_opt_stops_at_its_evaluation_budget(self):
        vehicle = make_vehicle()
        route = [make_stop(f"S{index}") for index in range(20)]
        budget = 7
        with patch("flows.planner._distance_between", return_value=0.0) as distance:
            result = _improve_two_opt(vehicle, route.copy(), max_evaluations=budget)

        self.assertEqual(result, route)
        self.assertEqual(distance.call_count, budget * 4)

    def test_two_opt_default_budget_is_explicit_and_positive(self):
        self.assertGreater(MAX_TWO_OPT_EVALUATIONS_PER_ROUTE, 0)
        self.assertEqual(MAX_TWO_OPT_EVALUATIONS_PER_ROUTE, 250_000)

    def test_empty_workload_returns_zero_distance_routes(self):
        result = plan_fleet(PlanningProblem((make_vehicle(),), ()))
        self.assertEqual(result.stops_assigned, 0)
        self.assertEqual(result.total_distance_km, 0)
        self.assertEqual(result.routes[0].stop_ids, ())

    def test_distance_includes_return_to_depot(self):
        vehicle = make_vehicle(latitude=0, longitude=0)
        stop = make_stop("S1", latitude=0, longitude=1)
        result = plan_fleet(PlanningProblem((vehicle,), (stop,)))
        self.assertAlmostEqual(result.total_distance_km, 2 * haversine_km(0, 0, 0, 1), places=8)

    def test_summary_metrics_match_routes(self):
        problem = PlanningProblem(
            (make_vehicle("V1", 50),),
            (make_stop("S1", 12), make_stop("S2", 8, longitude=0.2)),
        )
        result = plan_fleet(problem)
        self.assertEqual(result.total_load_kg, sum(route.load_kg for route in result.routes))
        self.assertAlmostEqual(result.total_distance_km, sum(route.distance_km for route in result.routes))
        self.assertEqual(result.routes[0].utilization_pct, 40.0)


class InputFileTests(unittest.TestCase):
    def write_input(self, content: bytes) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "workload.json"
        path.write_bytes(content)
        return path

    def test_duplicate_json_keys_are_rejected(self):
        path = self.write_input(b'{"vehicles": [], "vehicles": [], "stops": []}')
        with self.assertRaisesRegex(ValidationError, "duplicate key 'vehicles'"):
            load_problem(path)

    def test_non_standard_nan_constant_is_rejected(self):
        path = self.write_input(
            b'{"vehicles": [{"id":"V1","capacity_kg":NaN,"latitude":0,"longitude":0}],"stops": []}'
        )
        with self.assertRaisesRegex(ValidationError, "not permitted"):
            load_problem(path)

    def test_non_standard_infinity_constant_is_rejected(self):
        path = self.write_input(
            b'{"vehicles": [{"id":"V1","capacity_kg":Infinity,"latitude":0,"longitude":0}],"stops": []}'
        )
        with self.assertRaisesRegex(ValidationError, "not permitted"):
            load_problem(path)

    def test_extremely_long_integer_token_is_rejected_cleanly(self):
        path = self.write_input(
            b'{"vehicles": [{"id":"V1","capacity_kg":' + (b"9" * 5000) + b',"latitude":0,"longitude":0}],"stops": []}'
        )
        with self.assertRaisesRegex(ValidationError, "numeric value outside"):
            load_problem(path)

    def test_input_file_size_is_bounded(self):
        path = self.write_input(b" " * (MAX_INPUT_BYTES + 1))
        with self.assertRaisesRegex(ValidationError, "size limit"):
            load_problem(path)

    def test_invalid_utf8_is_rejected(self):
        path = self.write_input(b"{\xff}")
        with self.assertRaisesRegex(ValidationError, "not valid UTF-8"):
            load_problem(path)

    def test_excessive_json_nesting_is_rejected_cleanly(self):
        path = self.write_input(b'{"vehicles": [], "stops": [], "extra": '+ (b"[" * 12000) + b"null" + (b"]" * 12000) + b"}")
        with self.assertRaisesRegex(ValidationError, "nesting exceeds"):
            load_problem(path)

    def test_brackets_inside_json_strings_do_not_count_as_nesting(self):
        identifier = "[" * 150 + "]" * 150
        payload = {
            "vehicles": [{"id": identifier, "capacity_kg": 1, "latitude": 0, "longitude": 0}],
            "stops": [],
        }
        self.assertEqual(load_problem(self.write_input(json.dumps(payload).encode("utf-8"))).vehicles[0].id, identifier)

    def test_vehicle_count_is_bounded(self):
        vehicle = {"id": "V", "capacity_kg": 1, "latitude": 0, "longitude": 0}
        payload = {"vehicles": [vehicle] * (MAX_VEHICLES + 1), "stops": []}
        with self.assertRaisesRegex(ValidationError, "more than"):
            problem_from_dict(payload)

    def test_stop_count_is_bounded(self):
        vehicle = {"id": "V", "capacity_kg": 1, "latitude": 0, "longitude": 0}
        stop = {"id": "S", "demand_kg": 0.1, "latitude": 0, "longitude": 0}
        payload = {"vehicles": [vehicle], "stops": [stop] * (MAX_STOPS + 1)}
        with self.assertRaisesRegex(ValidationError, "more than"):
            problem_from_dict(payload)


if __name__ == "__main__":
    unittest.main()
