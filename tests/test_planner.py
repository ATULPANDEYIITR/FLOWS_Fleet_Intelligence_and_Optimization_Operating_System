"""Unit tests for validation, capacity assignment, and route planning."""

import math
import unittest

from flows.io import problem_from_dict
from flows.models import DeliveryStop, PlanningProblem, ValidationError, Vehicle
from flows.planner import PlanningError, _improve_two_opt, _route_distance, haversine_km, plan_fleet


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
        with self.assertRaisesRegex(ValidationError, "at least one vehicle"):
            problem_from_dict({"vehicles": [], "stops": []})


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

    def test_stop_larger_than_every_vehicle_is_rejected(self):
        problem = PlanningProblem((make_vehicle(capacity=5),), (make_stop("S1", 6),))
        with self.assertRaisesRegex(PlanningError, "above every vehicle"):
            plan_fleet(problem)

    def test_overall_capacity_shortfall_is_rejected(self):
        problem = PlanningProblem((make_vehicle(capacity=5),), (make_stop("S1", 4), make_stop("S2", 2)))
        with self.assertRaises(PlanningError):
            plan_fleet(problem)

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


if __name__ == "__main__":
    unittest.main()
