"""Tests for the Typer command-line interface."""

from __future__ import annotations

import pytest

pytest.importorskip("typer")

from typer.testing import CliRunner

from cli.quantx_cli import app, main


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def test_help(runner) -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "QuantX" in result.output


def test_run_command(runner) -> None:
    result = runner.invoke(app, ["run", "--symbols", "AAPL,MSFT"])
    assert result.exit_code == 0
    assert "Starting QuantX" in result.output


def test_simulate_command(runner) -> None:
    result = runner.invoke(
        app, ["simulate", "--strategy", "momentum", "--ticks", "10", "--symbol", "AAPL"]
    )
    assert result.exit_code == 0
    assert "Simulating" in result.output


def test_benchmark_command(runner) -> None:
    result = runner.invoke(app, ["benchmark", "--orders", "1000"])
    assert result.exit_code == 0
    assert "Benchmarking" in result.output


def test_dashboard_command(runner) -> None:
    result = runner.invoke(app, ["dashboard", "--port", "9999"])
    assert result.exit_code == 0
    assert "Launching dashboard" in result.output


def test_replay_command(runner) -> None:
    result = runner.invoke(app, ["replay", "--source", "LOBSTER", "--path", "x.txt"])
    assert result.exit_code == 0
    assert "Replaying" in result.output


def test_backtest_command(runner) -> None:
    result = runner.invoke(app, ["backtest", "--strategy", "mean_reversion", "--path", "x.txt"])
    assert result.exit_code == 0
    assert "Backtesting" in result.output


def test_report_command(runner) -> None:
    result = runner.invoke(app, ["report", "--out", "out.html"])
    assert result.exit_code == 0
    assert "Generating" in result.output


def test_main_invokes_app() -> None:
    # main() simply delegates to app(); smoke test it does not raise
    # in a headless context (it will try to parse sys.argv, which is empty).
    # Typer calls sys.exit(0) on clean parse with no command.
    import contextlib

    with contextlib.suppress(SystemExit):
        main()
