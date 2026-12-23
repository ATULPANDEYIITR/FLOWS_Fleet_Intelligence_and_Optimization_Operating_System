# FLOWS implementation plan

## Project purpose

FLOWS is a local fleet-planning command-line application. It accepts a JSON fleet and delivery workload, assigns every delivery to a vehicle without exceeding payload capacity, builds depot-return routes, and emits a machine-readable operating plan. It is a deterministic planning heuristic, not an exact vehicle-routing solver or a live road-navigation service.

## Definition of done

- [x] Document the vehicle and delivery JSON contract.
- [x] Validate required fields, identifiers, positive payload values, finite numbers, coordinate ranges, and unique IDs.
- [x] Reject duplicate JSON keys, non-standard `NaN`/`Infinity` tokens, invalid UTF-8, JSON nesting beyond 100 containers, enforced independently of parser-version recursion behavior, and unsupported oversized numeric tokens.
- [x] Bound file size (5 MiB), vehicle count (100), and stop count (1,000).
- [x] Preserve source workloads by rejecting output paths that resolve to the input through a path alias, symlink, or hard link.
- [x] Provide stable JSON output to standard output or an atomically replaced output file.
- [x] Provide both `python main.py` and `python -m flows` entry points with one centralized version string.
- [x] Assign every accepted stop exactly once or return a clear infeasibility error.
- [x] Enforce vehicle capacity with an explicit small floating-point tolerance and avoid aggregate numeric overflow.
- [x] Build depot-return routes using Haversine great-circle distances, cheapest insertion, and deterministic 2-opt refinement.
- [x] Add tests for geometry boundaries, model validation, malformed and hostile input, capacity edges, output safety, and CLI execution.
- [x] Document algorithm limits, setup, input/output, security boundaries, Docker, CI, and troubleshooting.
- [x] Configure CI for supported Python 3.11, 3.12, 3.13, and 3.14 releases.
- [x] Add a Docker build and sample-run smoke test to CI, exercising the image without network, with a read-only root filesystem, all capabilities dropped, and no privilege escalation.
- [x] Prevent checkout tokens from being persisted in the CI runner's Git configuration.
- [x] Exclude environment files, Git metadata, tests, virtual environments, bytecode, and logs from the Docker build context.
- [x] Pass the expanded local suite (49 tests) and Python compilation on Python 3.13.5.
- [x] Pass the final GitHub Actions matrix and Docker smoke test. Run [#6](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51231759448) passed Python 3.11, 3.12, 3.13, 3.14, and the container job.
- [x] Verify a fresh hosted-runner checkout, compilation, 49-test suite, sample CLI execution, and JSON output validation. A separate interactive shell clone remains unavailable because this environment cannot resolve `github.com`.
- [ ] Create annotated backup and release tags. The connected GitHub actions do not expose Git tag-object or tag-ref creation; the original state is preserved on `backup-before-agent`.
- [ ] Hosted deployment is not applicable to this batch CLI without a configured hosting target. No paid service or production resource will be created.

## Prioritized milestones

1. **Core engine**: validated domain models, geodesic distance, capacity assignment, route insertion, and 2-opt refinement. Completed.
2. **Operational interface**: strict JSON loading, stable output, actionable errors, sample data, and CLI tests. Completed.
3. **Quality and resilience**: supported Python matrix, regression tests, input bounds, source-file overwrite protection, filtered container build context, and restricted container smoke test. Completed and remotely verified.
4. **Operations and documentation**: README, changelog, plan, progress log, environment template, ignore rules, Docker instructions, and troubleshooting. Completed.
5. **Release readiness**: remote CI and hosted-runner checkout verified; annotated tags remain blocked by current GitHub tool capabilities.

## Decisions and constraints

- Python 3.11+ and the Python standard library only. Python 3.10 was dropped because it reached end of life on 2026-10-01.
- Coordinates are decimal-degree latitude/longitude; distances are great-circle kilometres, not road distances or ETAs.
- Each vehicle starts and finishes at its configured depot coordinate.
- Capacity is payload weight in kilograms. Time windows, vehicle dimensions, traffic, fuel, driver shifts, live GPS, telematics, and road-network routing remain outside scope.
- Assignment uses best-fit-decreasing capacity packing, cheapest insertion, and deterministic 2-opt. The heuristic can fail to find a feasible packing even when another assignment exists; it never silently drops stops.
- Input guardrails are fixed at 5 MiB, 100 vehicles, and 1,000 delivery stops for predictable local processing.
- No hosted service, database, telemetry, secret, external routing API, or paid integration is introduced.
