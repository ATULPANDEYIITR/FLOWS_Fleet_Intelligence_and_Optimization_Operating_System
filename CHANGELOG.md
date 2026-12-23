# Changelog

All notable changes to FLOWS are documented here.

## 1.2.0 - 2026-12-23

### Added

- Installable PEP 517 wheel with explicit package discovery and the `flows` console command.
- CI checks for source installation and the installed console entry point on Python 3.11 through 3.14.
- Regression tests for best-fit route-cost pruning, deterministic tie handling, seeded workload invariants, and the 2-opt work budget.

### Improved

- Evaluate route insertion costs only for vehicles tied at the minimum remaining-capacity score, preserving the former lexicographic selection behavior.
- Bound 2-opt to 250,000 edge-pair evaluations per route to prevent pathological CPU consumption on large workloads.
- Raise the package version to 1.2.0.

## 1.1.0 - 2026-12-23

### Added

- Strict JSON parsing that rejects duplicate object keys, non-standard numeric constants, invalid UTF-8, and excessive nesting.
- Clear validation errors for integer tokens that exceed the Python JSON parser's supported numeric range.
- Parser-independent JSON nesting limit of 100 containers, with bracket characters inside strings ignored.
- Input limits of 5 MiB, 100 vehicles, and 1,000 delivery stops.
- Protection against writing a plan over its source input, including path aliases, symlinks, and hard links.
- Bounded symmetric great-circle distance caching and safer antimeridian/antipodal calculations.
- Explicit handling of floating-point capacity boundaries and aggregate payload overflow.
- A `python -m flows` entry point alongside the backward-compatible `main.py` entry point.
- CI coverage for supported Python 3.11 through 3.14 and a Docker image build/run smoke test.
- A filtered Docker build context that excludes environment files, Git metadata, CI configuration, tests, virtual environments, logs, and bytecode.
- Restricted container smoke test with no network access, a read-only root filesystem, all Linux capabilities dropped, and no privilege escalation.
- GitHub Actions checkout steps that do not persist the checkout token in local Git configuration.

### Changed

- Require Python 3.11 or newer because Python 3.10 reached end of life in October 2026.
- Centralize the CLI version string in the package metadata.
- Enforce immutable tuple-based planning collections.
- Update the Docker base image and GitHub Actions to supported major releases.

## 1.0.0 - 2026-12-23

- Initial capacity-aware fleet planner, JSON CLI, Haversine route estimation, deterministic insertion, and 2-opt improvement.
- Unit and CLI tests, GitHub Actions matrix, Docker image, and operating documentation.
