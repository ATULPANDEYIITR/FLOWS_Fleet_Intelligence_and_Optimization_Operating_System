"""Backward-compatible entry point for the FLOWS command-line planner."""

from flows.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
