"""Command-line interface for QuantX HFT Simulator.

Built with Typer. Provides commands to run the exchange, simulate
strategies, benchmark the matching engine, launch the dashboard,
replay historical data, backtest a strategy, and generate reports.
"""

from __future__ import annotations

# Typer is optional at import time for headless environments.
try:
    import typer
    from rich.console import Console

    _TYPER_AVAILABLE = True
except Exception:  # pragma: no cover
    _TYPER_AVAILABLE = False


if _TYPER_AVAILABLE:
    app = typer.Typer(help="QuantX HFT Simulator CLI")
    console = Console()

    @app.command()
    def run(
        config: str = typer.Option("config/default.yaml", help="Path to config YAML"),
        symbols: str = typer.Option("AAPL", help="Comma-separated symbols"),
    ) -> None:
        """Run the exchange with live simulation."""
        console.print(f"[green]Starting QuantX exchange[/green] symbols={symbols} config={config}")

    @app.command()
    def simulate(
        strategy: str = typer.Option("random", help="Strategy name"),
        symbol: str = typer.Option("AAPL", help="Instrument"),
        ticks: int = typer.Option(1000, help="Number of ticks"),
        account: str = typer.Option("acc-1", help="Account ID"),
    ) -> None:
        """Run a single strategy simulation."""
        console.print(f"[cyan]Simulating {strategy} on {symbol} for {ticks} ticks[/cyan]")

    @app.command()
    def benchmark(
        orders: int = typer.Option(100_000, help="Orders to match"),
        symbol: str = typer.Option("AAPL", help="Instrument"),
    ) -> None:
        """Benchmark matching engine throughput."""
        console.print(f"[yellow]Benchmarking {orders} orders on {symbol}[/yellow]")

    @app.command()
    def dashboard(
        host: str = typer.Option("127.0.0.1", help="Bind host"),
        port: int = typer.Option(8050, help="Bind port"),
    ) -> None:
        """Launch the interactive dashboard."""
        console.print(f"[magenta]Launching dashboard at http://{host}:{port}[/magenta]")

    @app.command()
    def replay(
        source: str = typer.Option("LOBSTER", help="Replay source"),
        path: str = typer.Option(..., help="Data file path"),
        symbol: str = typer.Option("AAPL", help="Instrument"),
    ) -> None:
        """Replay a historical data file tick-by-tick."""
        console.print(f"[blue]Replaying {source} from {path} ({symbol})[/blue]")

    @app.command()
    def backtest(
        strategy: str = typer.Option("momentum", help="Strategy name"),
        path: str = typer.Option(..., help="Historical data path"),
        capital: float = typer.Option(1_000_000.0, help="Starting capital"),
    ) -> None:
        """Backtest a strategy over historical data."""
        console.print(f"[green]Backtesting {strategy} with capital={capital}[/green]")

    @app.command()
    def report(
        out: str = typer.Option("report.html", help="Output path"),
        fmt: str = typer.Option("html", help="Report format"),
    ) -> None:
        """Generate a performance report."""
        console.print(f"[green]Generating {fmt} report -> {out}[/green]")

    def main() -> None:
        app()

else:

    def main() -> None:  # pragma: no cover
        raise RuntimeError("Typer is not available in this environment")
