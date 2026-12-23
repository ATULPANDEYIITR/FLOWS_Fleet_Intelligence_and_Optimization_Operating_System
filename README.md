# FLOWS: Fleet Intelligence and Optimization Operating System

FLOWS is an installable, dependency-free-at-runtime command-line tool for building capacity-aware fleet delivery plans. It reads a fleet and a set of delivery stops from JSON, assigns every stop to a vehicle without exceeding its payload capacity, constructs depot-return routes, and writes a machine-readable plan. The package provides a `flows` console command, `python -m flows`, and the backward-compatible `main.py` entry point.

The planner is a deterministic heuristic, not an exact vehicle-routing solver. It uses best-fit-decreasing capacity assignment, cheapest route insertion, and a bounded 2-opt local improvement pass. Distance is estimated from coordinates with the Haversine formula. It is not a road-network distance, travel-time, traffic, or ETA service.

## Features

- Validate vehicle capacity, stop demand, unique IDs, numeric values, and geographic coordinates.
- Assign delivery stops without exceeding any vehicle's payload limit.
- Build routes that start and end at the vehicle's configured depot.
- Reduce route length with cheapest insertion and 2-opt local search.
- Emit stable JSON summaries and per-vehicle route details.
- Return actionable errors and non-zero exit status for invalid or infeasible workloads.
- Run with Python's standard library only; no API keys or environment variables are required.

## Requirements

- Python 3.11 or newer (supported CI matrix: 3.11 through 3.14).
- No third-party runtime packages. Source installation uses `setuptools` as a build-time tool only.
- Docker is optional and only needed for the container workflow.

## Quick start

Install the package from the repository root to create the `flows` command:

```bash
python -m pip install .
flows --version
flows --input data/sample_fleet.json
```

The package has no third-party runtime dependencies. `setuptools` is used only when building or installing the distribution.

To run directly from a source checkout without installing the package:

```bash
python main.py --input data/sample_fleet.json
```

The package entry point is also available:

```bash
python -m flows --input data/sample_fleet.json
```

Write the plan to a file:

```bash
python main.py --input data/sample_fleet.json --output fleet-plan.json
```

Check the CLI version:

```bash
python main.py --version
```

The command exits with status `0` on success and `2` when input, I/O, or planning fails. Errors are written to standard error. Output files are replaced atomically after a complete plan is rendered. The CLI refuses to overwrite the input file, including through a symlink or hard link.

## Input format

The input must be a UTF-8 JSON object with exactly two top-level fields: `vehicles` and `stops`. Unknown fields are rejected to catch misspellings early.

Each vehicle requires:

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Unique vehicle identifier |
| `capacity_kg` | positive number | Maximum payload weight |
| `latitude` | number | Depot latitude, from -90 to 90 |
| `longitude` | number | Depot longitude, from -180 to 180 |

Each stop requires:

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Unique delivery stop identifier |
| `demand_kg` | positive number | Payload required at the stop |
| `latitude` | number | Stop latitude, from -90 to 90 |
| `longitude` | number | Stop longitude, from -180 to 180 |

At least one vehicle is required. The `stops` array may be empty. IDs must be non-empty and have no leading or trailing whitespace. Duplicate JSON object keys, booleans, NaN, and infinite numeric values are rejected. The input file is limited to 5 MiB, 100 vehicles, and 1,000 stops to bound memory and route-planning work. All distances use decimal-degree coordinates and kilometres.

A minimal workload looks like this:

```json
{
  "vehicles": [
    {"id": "VAN-01", "capacity_kg": 500, "latitude": 28.6139, "longitude": 77.2090}
  ],
  "stops": [
    {"id": "DROP-01", "demand_kg": 120, "latitude": 28.6200, "longitude": 77.2100}
  ]
}
```

See [`data/sample_fleet.json`](data/sample_fleet.json) for a complete example.

## Output format

The output contains a `summary` and a `routes` array. The summary reports the fleet size, vehicles used, number of stops assigned, total payload, and total estimated distance. Every route reports the vehicle ID, ordered stop IDs, assigned load, capacity, utilization percentage, and depot-return distance. Numeric display values are rounded for readability; assignment calculations use unrounded values.

## Planning behavior and limits

1. Stops are processed by descending demand, with stop ID as a deterministic tie-breaker.
2. Best-fit-decreasing selects the feasible vehicle or vehicles with the least remaining capacity after assignment. Route geometry is evaluated only for vehicles tied at that best-fit score; this preserves the original tie ordering while avoiding unnecessary insertion searches.
3. Each stop is inserted at the position with the lowest added great-circle distance.
4. A deterministic first-improvement 2-opt pass reverses route segments when it reduces total distance. It evaluates at most 250,000 edge pairs per route. If the budget is exhausted, the best route found so far is returned; a large route may therefore retain an improving swap.
5. Each route returns to its vehicle's configured depot.

This is a practical baseline heuristic. It does not guarantee a globally optimal route or find every possible capacity-feasible packing. If the heuristic cannot place a stop, it reports an infeasible planning error rather than silently dropping work.

Road-network routing, time windows, traffic, vehicle dimensions, fuel, driver schedules, live GPS, predictive maintenance, and telemetry integrations are not implemented. Do not use the estimated straight-line distances as operational road ETAs.

## Configuration

There are no environment variables, credentials, external services, or paid integrations. Select the workload with `--input` and the output destination with `--output`. `.env.example` is included to make this explicit; it contains no secrets or required settings.

## Architecture

```text
main.py                 Backward-compatible command entry point
flows/
  models.py              Validated vehicle, stop, and workload models
  io.py                  Strict JSON loading and schema checks
  planner.py             Capacity assignment, Haversine, insertion, 2-opt
  cli.py                 Argument parsing, error handling, atomic output
  __init__.py             Central package version
  __main__.py             python -m flows entry point
data/
  sample_fleet.json      Runnable example workload
tests/
  test_planner.py        Model, validation, geometry, and planning tests
  test_cli.py            End-to-end CLI tests
.github/workflows/ci.yml Python version matrix and smoke test
```

## Development and testing

Run the complete test suite:

```bash
python -m unittest discover -s tests -v
```

Compile all Python modules:

```bash
python -m compileall -q flows main.py tests
```

Run the sample workflow and validate its JSON:

```bash
python main.py --input data/sample_fleet.json --output /tmp/fleet-plan.json
python -m json.tool /tmp/fleet-plan.json
```

GitHub Actions builds and installs the distribution, verifies the `flows` console entry point, runs compilation and unit/CLI tests, and executes a sample planning smoke test on Python 3.11, 3.12, 3.13, and 3.14 for pushes and pull requests targeting `main`. Checkout credentials are not persisted in the runner's Git configuration. A separate container job builds the image and runs the bundled workload without network access, with a read-only root filesystem, all Linux capabilities dropped, and privilege escalation disabled. The image build context is filtered by `.dockerignore`.

## Docker

Build the image:

```bash
docker build -t flows-fleet-planner .
```

Run the bundled example:

```bash
docker run --rm --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges flows-fleet-planner
```

Run a local workload by mounting its directory read-only and writing the plan to a mounted output directory:

```bash
docker run --rm \
  -v "$PWD/data:/workload:ro" \
  flows-fleet-planner \
  --input /workload/sample_fleet.json > fleet-plan.json
```

The container uses the supported Python 3.14 slim image, runs as a non-root user, and does not expose a network port. CI additionally verifies operation with no network, a read-only root filesystem, dropped Linux capabilities, and no-new-privileges. `.dockerignore` excludes Git metadata, CI files, tests, virtual environments, bytecode, logs, and environment files from the build context.

## Deployment

FLOWS is a batch CLI, not a long-running web service. The Docker image is the deployable artifact for a scheduled job, internal worker, or operator workstation. No cloud deployment target or credentials were configured in the repository, so no hosted service is provisioned by this project.

## Security and data handling

- The application reads only the input file named by the operator and writes only the requested output path.
- It makes no network requests and collects no telemetry.
- Docker build context rules exclude `.env` files, Git metadata, CI configuration, tests, virtual environments, logs, and bytecode.
- Input values are validated before planning; duplicate JSON keys, non-finite values, unexpected fields, and excessive JSON nesting are rejected. Input size and array counts are bounded.
- The output is rendered fully before an atomic replacement, reducing the chance of leaving a partially written result.
- Avoid including personal or sensitive information in vehicle and stop IDs. Coordinates and workload data remain in local files unless the operator deploys the container elsewhere.

## Troubleshooting

| Problem | Resolution |
|---|---|
| `--input is required` | Provide a JSON workload with `--input path/to/file.json`. |
| `No such file or directory` | Check the input path and current working directory. |
| `not valid UTF-8` or JSON parse error | Save the input as UTF-8 and validate its JSON syntax. |
| `unsupported field` | Remove unknown properties or correct misspelled field names. |
| duplicate vehicle or stop IDs | Give every vehicle and stop a unique ID. |
| stop exceeds every vehicle's capacity | Increase a suitable vehicle capacity or split the delivery into valid stops. |
| no remaining vehicle capacity | Reduce assigned demand or add sufficient fleet capacity. |
| output path cannot be written | Check directory existence and filesystem permissions. |

## Project records

- [`PLAN.md`](PLAN.md): definition of done, milestones, and design constraints.
- [`PROGRESS.md`](PROGRESS.md): implementation status, verification, and blockers.
- [`CHANGELOG.md`](CHANGELOG.md): release-level changes.
