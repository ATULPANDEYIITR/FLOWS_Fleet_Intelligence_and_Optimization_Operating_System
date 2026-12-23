"""Enable command-line execution with python -m flows."""

from .cli import main


if __name__ == "__main__":
    raise SystemExit(main())
