"""Command-line interface for FLOWS fleet planning."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Sequence

from . import __version__
from .io import load_problem
from .models import ValidationError
from .planner import PlanningError, plan_fleet


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flows",
        description="Assign delivery stops to a capacity-constrained fleet and build routes.",
    )
    parser.add_argument("--input", required=True, type=Path, help="path to a UTF-8 JSON fleet workload")
    parser.add_argument("--output", type=Path, help="write the JSON plan to this path instead of standard output")
    parser.add_argument("--version", action="version", version=f"FLOWS {__version__}")
    return parser


def _same_file_path(source: Path, destination: Path) -> bool:
    """Return true for equal paths, symlinks, and existing hard links."""
    try:
        if source.resolve() == destination.resolve():
            return True
        return source.samefile(destination)
    except FileNotFoundError:
        return False
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValidationError("input and output paths cannot be compared safely.") from exc


def _write_atomically(destination: Path, content: str) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        temporary_path.replace(destination)
    except OSError:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.output is not None and _same_file_path(args.input, args.output):
            raise ValidationError("--output must not refer to the input file; choose a different destination.")
        problem = load_problem(args.input)
        plan = plan_fleet(problem)
        rendered = json.dumps(plan.to_dict(), indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            _write_atomically(args.output, rendered)
        else:
            sys.stdout.write(rendered)
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, PlanningError) as exc:
        print(f"flows: error: {exc}", file=sys.stderr)
        return 2
    return 0
