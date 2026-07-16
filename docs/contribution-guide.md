# Contribution Guide

Thank you for contributing to QuantX. This guide explains the workflow
and standards expected for all changes.

## Standards

- **Python 3.13** with 100% type hints.
- **SOLID** and **Clean Architecture** principles.
- **Immutable** domain models (Pydantic `frozen=True` where possible).
- **Dependency injection** — engines receive callbacks/deps, not globals.
- **Tests** — every new module ships with unit tests; target ≥ 95% coverage.
- **Documentation** — public APIs documented with docstrings and README/mkdocs updates.

## Workflow

1. Fork and create a feature branch: `git checkout -b feat/short-name`.
2. Install dev deps: `uv sync --extra dev`.
3. Make changes with tests.
4. Run the quality gate locally:
   ```bash
   uv run ruff check .
   uv run black .
   uv run mypy .
   uv run pytest
   ```
5. Commit using conventional messages (`feat:`, `fix:`, `refactor:`).
6. Open a pull request; CI must pass (lint, type-check, tests, docker build).

## Code Style

- Line length: 100 (Black + Ruff aligned).
- Imports sorted via Ruff isort (first-party packages declared in `pyproject.toml`).
- Prefer `Decimal` for prices/quantities to avoid floating-point drift.
- No silent `except:` — catch specific exceptions and log via `loguru`.

## Adding a Strategy

1. Create `strategies/your_strategy.py` subclassing `BaseStrategy`.
2. Add to `strategies/__init__.py`.
3. Register the type in `simulation/_build_strategy`.
4. Add unit tests in `tests/test_strategies_latency.py`.

## Reporting Bugs

Open an issue with a minimal reproduction, expected vs actual behavior,
and environment details (OS, Python version, `uv` version).
