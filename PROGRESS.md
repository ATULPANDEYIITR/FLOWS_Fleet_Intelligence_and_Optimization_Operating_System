# FLOWS progress

## Repository baseline and preservation

- Verified read, write, and admin permissions for the connected GitHub account.
- Confirmed `main` is the default branch and was unprotected at the start of work.
- Initial commit before changes: `397aac183129b0b9738214d69dbe94732472be53`.
- Created `backup-before-agent` from that original commit. The branch remains a restorable copy of the untouched initial repository.
- Initial repository had five root files, two commits, no CI workflow, no issues, and no pull requests. `main.py` and `main.cpp` were initialization placeholders.

## Published implementation

- Commit [`e0b7cea`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/e0b7cea544f52c276b61567b50d0eef3c154187f): implemented the fleet planner, validated models, strict JSON input, route heuristic, CLI, tests, CI, Dockerfile, and documentation; removed the unused C++/CMake placeholder.
- Commit [`7490a89`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/7490a892b04f9227fade9d58a01b8c32c095e3e2): recorded first-pass CI and environment/API limitations.
- Commit [`eff31f8`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/eff31f86b6d9d7aa4be0dbddca585fe9041336c0): added Python 3.11-3.14 CI, Docker build/run smoke test, hardened JSON/input guardrails, source-file overwrite protection, route-distance caching, numerical boundary handling, and module execution.
- Commit [`3bb6e01`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/3bb6e01579d3aa9e9e6d13105a0a7eda2e668bda): normalized parser errors from extremely long integer tokens and added a regression test.
- Commit [`7580c0c`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/7580c0c1f8dd0070c6f577d778e1324044141e5d): added a parser-independent 100-level JSON container limit and delimiter-in-string regression coverage.
- Commit [`8f2122b`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/8f2122bedd11f6ea74d3e55169e3a84a481eebb0): disabled persisted checkout credentials, added `.dockerignore`, and hardened the Docker smoke test with no network, a read-only root filesystem, dropped Linux capabilities, and no privilege escalation.
- Commit [`9287df5`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/9287df52daa1be416d4f05a5ba7950314a92e056): optimized best-fit candidate selection, bounded 2-opt work, added randomized invariance and evaluation-budget tests, and raised the package version to 1.2.0.
- Commit [`fa89cb7`](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/commit/fa89cb765caadb910f11cd7f09eba15b5537672b): fixed package discovery, added a PEP 517 build configuration and `flows` console script, and added package installation checks to CI.

## Refinements completed (2026-12-23)

- Raised the supported baseline from Python 3.10 to Python 3.11 because Python 3.10 reached end of life on 2026-10-01.
- Updated CI to Python 3.11-3.14, `actions/checkout@v7`, `actions/setup-python@v7`, concurrency cancellation, least-privilege read-only permissions, job timeouts, and non-persisted checkout credentials.
- Added a container job that builds the Docker image and runs the sample workload without publishing it. The smoke test uses `--network=none`, `--read-only`, `--cap-drop=ALL`, and `--security-opt=no-new-privileges`.
- Added `.dockerignore` rules to keep environment files, Git metadata, CI files, tests, virtual environments, bytecode, and logs out of the Docker build context.
- Hardened JSON loading: rejects duplicate object keys, non-standard `NaN`/`Infinity`, invalid UTF-8, nesting deeper than 100 containers regardless of Python parser behavior, and oversized integer tokens.
- Added an input cap of 5 MiB, a maximum of 100 vehicles, and a maximum of 1,000 delivery stops.
- Added source-file overwrite protection for identical paths, symlinks, and hard links; atomic output remains in place.
- Added bounded symmetric Haversine caching, antimeridian and antipodal numeric clamping, `math.fsum`, exact-capacity tolerance, and aggregate-payload overflow handling.
- Optimized best-fit vehicle selection: only vehicles tied at the minimum remaining-capacity score incur route insertion geometry checks. One hundred seeded differential comparisons matched the previous candidate tuple selection output.
- Bounded deterministic first-improvement 2-opt to 250,000 edge-pair evaluations per route. The route may retain an unexamined improving swap when that budget is exhausted, avoiding unbounded CPU use.
- Enforced tuple-based immutable planning collections, centralized the version at 1.2.0, added the installable `flows` console command and PEP 517 wheel build, and preserved `python -m flows` and `main.py`.
- Updated README, changelog, plan, and environment/configuration guidance.

## Local verification

- Runtime: Python 3.13.5.
- `python -m compileall -q flows main.py tests`: passed.
- `python -m unittest discover -s tests -v`: 54 tests passed.
- `python -m flows --input data/sample_fleet.json --output /tmp/flows-module-plan.json`: passed.
- `python -m json.tool /tmp/flows-module-plan.json`: passed.
- `python main.py --version` and the installed `flows --version`: report `FLOWS 1.2.0`.
- The example workload assigns all four stops across two vehicles, with a total assigned payload of 1,200 kg and an estimated depot-return distance of 76.510 km.
- 1,000-stop / 100-vehicle synthetic benchmark on Python 3.13.5: 9.358 seconds, all stops assigned, one vehicle used, 500,599 insertion-position evaluations, with the 250,000-pair 2-opt budget enforced. This is an indicative local benchmark, not a production SLA.
- Package wheel built successfully with setuptools, installed into a clean virtual environment without runtime dependencies, and ran `flows --version` plus the sample workload successfully.
- No external runtime dependencies, API credentials, or hosted-service configuration were introduced. Setuptools is used only as a source-build backend.

## Remote verification status

- The initial CI run [#1](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51228217679) passed all four jobs on Python 3.10, 3.11, 3.12, and 3.13.
- Intermediate CI run [#5](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51231441822) exposed a Python 3.14 parser-recursion difference. The failing test led to an explicit, parser-independent 100-level depth check.
- Final CI run [#6](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51231759448) completed successfully: Python 3.11, 3.12, 3.13, 3.14, and the Docker build/run smoke test all passed.
- CI run [#7](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51232183238) validated the documentation update, again passing all four Python jobs and the Docker smoke test.
- CI run [#8](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51232379699) passed all four Python jobs and confirmed the Docker image builds and runs under the restricted no-network, read-only, no-capability, no-privilege-escalation settings.
- CI run [#9](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51234367441) passed Python 3.11-3.14 and the restricted Docker test after the bounded-search optimization.
- CI run [#10](https://github.com/ATULPANDEYIITR/FLOWS_Fleet_Intelligence_and_Optimization_Operating_System/actions/runs/51234891277) passed Python 3.11-3.14 and Docker after adding source installation and the `flows` console entry-point check.
- GitHub Actions performed a fresh checkout of the source and executed compilation, all tests, the documented CLI sample, JSON validation, and the Docker image build/run. A separate interactive shell clone remains unavailable because this environment cannot resolve `github.com`.
- The connected GitHub tools do not expose tag-object/ref creation. The original state remains preserved on `backup-before-agent`, but annotated backup and release tags are not created.
- Docker is not installed in the local execution environment. The GitHub Actions Docker build/run smoke test passed on a hosted runner.
- FLOWS remains a local batch CLI. There is no configured host, live service, or deployment credential, so no hosted deployment was attempted.

## Next steps

1. Create annotated backup and release tags when tag-object/ref creation is available. The original state is already preserved on `backup-before-agent`.
2. Run a separate shell-based clean clone if GitHub DNS/network access becomes available; the hosted-runner checkout and smoke workflow are already green.
