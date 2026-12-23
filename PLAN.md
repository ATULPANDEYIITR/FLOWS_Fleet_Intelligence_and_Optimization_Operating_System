# FLOWS implementation plan

## Project purpose

FLOWS is a local fleet-planning command-line application. It accepts a JSON fleet and delivery workload, assigns every delivery to a vehicle without exceeding payload capacity, builds depot-return routes, and emits a machine-readable operating plan. The initial implementation is dependency-free and does not claim to solve the vehicle-routing problem to a global optimum.

## Definition of done

- [x] A documented, versioned JSON input contract for vehicles and delivery stops.
- [x] Validation for required fields, IDs, numeric values, finite values, coordinates, and payload capacity.
- [x] Deterministic capacity-aware vehicle assignment.
- [x] Route construction with depot return distance and a local 2-opt improvement pass.
- [x] CLI output to standard output or an atomically replaced JSON file.
- [x] Actionable non-zero exits for malformed input, I/O failures, and infeasible workloads.
- [x] Unit and CLI tests covering success, validation, capacity, geometry, and failure paths.
- [x] CI matrix covering supported Python versions and a sample-run smoke test.
- [x] README, changelog, progress log, environment template, ignore rules, and container instructions.
- [x] GitHub Actions matrix verification on Python 3.10, 3.11, 3.12, and 3.13 (all jobs passed).
- [ ] Fresh remote clone (blocked because the execution shell cannot resolve github.com; the committed remote tree was verified through the GitHub API).
- [x] Preserve the original state on the `backup-before-agent` branch.
- [ ] Annotated backup tag and release tag (the connected GitHub actions do not expose tag-object/ref creation).
- [x] Dockerfile prepared for local container execution.
- [ ] Docker build verification (Docker is unavailable in the execution environment).
- [ ] Hosted deployment (not applicable to a local batch CLI without a configured hosting target).

## Prioritized milestones

1. **Core engine**: implement validated domain models, geodesic distance, capacity assignment, route insertion, and 2-opt refinement.
2. **Operational interface**: add strict JSON loading, stable JSON output, actionable errors, sample data, and CLI tests.
3. **Quality gates**: add a standard-library unit suite and GitHub Actions matrix; remove the unused C++ hello-world scaffold.
4. **Operations and documentation**: document algorithms, constraints, security boundaries, setup, usage, Docker, CI, and troubleshooting; maintain this plan and `PROGRESS.md`.
5. **Release readiness**: verify remote CI, fresh clone behavior, and release metadata where the connected GitHub capabilities permit.

## Decisions and constraints

- Python 3.10+ and the standard library only: predictable local setup without third-party package or supply-chain requirements.
- Coordinates are latitude/longitude in decimal degrees; route lengths are great-circle kilometres (Haversine), not road-network ETAs.
- Each vehicle starts and finishes at its configured depot coordinate.
- Capacity is payload weight in kilograms. Time windows, vehicle dimensions, road restrictions, traffic, fuel, driver shifts, and live telematics are outside this initial scope.
- Assignment uses best-fit-decreasing capacity packing, cheapest insertion, and deterministic 2-opt local search. This is a heuristic and does not guarantee a globally shortest or feasible solution for every mathematically feasible bin-packing instance.
- No hosted service, database, telemetry, secrets, or external API is introduced.
