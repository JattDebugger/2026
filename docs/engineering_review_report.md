# QuantX HFT Simulator — Engineering Review Report

**Scope:** Institutional-grade quality review of the full trading-stack
simulator: domain models, limit order book, matching engine, exchange
orchestration, market data, risk engine, analytics, execution,
strategies, latency/market-impact modeling, replay, REST/WebSocket APIs,
CLI, dashboard, simulation, and configuration.

**Mandate:** Improve quality only — no new features, no removed features.

**Environment:** Python 3.14.2, dedicated `.venv`, `pytest` (cov +
benchmark + hypothesis + asyncio), `ruff`, `black`, `mypy --strict`.

---

## 1. Quality Gates — Final Status

| Gate | Result |
|------|--------|
| Unit / Integration tests | **PASS** — 0 failures |
| Stress test (1,000,000 orders) | **PASS** — FIFO + price-time invariants hold |
| Property tests (hypothesis) | **PASS** — matching/book invariants hold |
| Coverage | **95%** (target ≥ 95% met) |
| `ruff check` | **Clean** — 0 errors |
| `black --check` | **Clean** — formatted |
| `mypy` (strict, source) | **Clean** — 0 issues in 88 files |

---

## 2. Test & Benchmark Coverage

- **Unit/integration:** order book, matching engine, exchange, risk,
  analytics, market impact, market data, portfolio, strategies,
  latency, replay, REST, WebSocket, dashboard, CLI.
- **Stress:** `test_million_orders_stress` seeds 1,000 price levels ×
  1,000 units and sweeps 1,000,000 market buys; asserts every unit is
  consumed and the book fully drains. `test_million_orders_deterministic_fill`
  asserts FIFO + price-time priority holds at scale (seed-0 → seed-1 →
  seed-2 hit first).
- **Property (hypothesis):** best-price-first sweep, FIFO same-price
  earliest fill, non-crossing rests, book price-ascending + total-volume
  invariants.
- **Benchmarks (pytest-benchmark):** matching, order book, risk,
  analytics hot paths.

### Benchmark Results

| Benchmark | Throughput |
|-----------|------------|
| **Stress (full stack)** | **1,000,000 orders in 33.99 s → 29,419 orders/sec** |
| Matching engine (per ~1k-op batch) | ~37 OPS (≈ 37 k orders/sec) |
| Order book add/cancel (per ~1k ops) | ~62 OPS |
| Risk engine apply_execution (per ~1k) | ~57 OPS |
| Analytics full_report (per ~1k-pt series) | ~528 OPS |

> The stress number includes trade generation, taker/maker execution
> emission, risk application, and market-data dispatch on **every**
> match — i.e. realistic full-stack latency, not a bare matching loop.

---

## 3. Bugs Found & Fixed

### 3.1 Correctness (production)

1. **Matching engine — taker fees never charged.**
   `_emit_execution` was invoked with `aggressor.value` (`"BUY"`/`"SELL"`)
   instead of the literal `"taker"`. The fee branch
   (`fee = ... if liquidity == "taker"`) therefore never triggered, so
   aggressive orders were never charged fees. Fixed to pass `"taker"`;
   maker fee correctly stays `0`.

2. **Random trader — non-deterministic.**
   Used the global `random` module, so the same seed produced different
   order streams run-to-run (broke reproducible backtests). Replaced with
   an encapsulated `self._rng = random.Random(seed)` and routed all draws
   through it.

3. **REST API — `ValueError` on bad enum returned HTTP 500.**
   `OrderSide(req.side.upper())` raises `ValueError` for an invalid side,
   but the handler only caught `KeyError`, surfacing a 500. Widened to
   `except (KeyError, ValueError)` → HTTP 400.

4. **WebSocket `BroadcastHub` — asymmetric fan-out (real bug).**
   `drain()` dispatched only by the message's *own* channel. A subscriber
   to `StreamChannel.ALL` therefore **never received specific-channel
   messages** (only `publish(ALL, …)` reached it). Fixed so `drain()`
   unions `ALL`-subscribers on every specific-channel dispatch. This was
   caught by `test_server_push_all_channels`.

5. **Limit order book — untyped `None` price path.**
   `add_order` consumed `order.price` (typed `Decimal | None`) into the
   typed `SortedDict[Decimal, PriceLevel]` without a guard. Added an
   explicit `price is None` guard (only priced/limit orders rest), which
   both removes a latent crash and satisfies the type checker.

6. **Replay engine — abstract-class typing.**
   `_PARSERS` was widened to the abstract `ReplayParser` base, causing a
   mypy "cannot instantiate abstract class" error. Annotated with the
   concrete parser union so instantiation is sound.

7. **Market-maker `**params` typing.**
   `**params: object` made mypy reject forwarding `**params` into the
   base `levels: int` parameter. Changed to `**params: Any` (consistent
   with `BaseStrategy`).

### 3.2 Dead code / hygiene

- `exchange.submit_order`: removed an unused `rejected = order.model_copy(…)`
  assignment (the rejection event is emitted without it).
- `AlmgrenChriss.optimal_schedule`: removed an unused `eta` local.
- Test files: removed unused `trades` / `bids` locals.

---

## 4. Test Infrastructure Added (this review)

Brought coverage from **73% → 95%** by closing gaps across modules that
had little or no coverage:

- `test_api.py` — all 7 REST endpoints incl. invalid-enum 400, cancel 404,
  book 404, in-memory deps.
- `test_websocket.py` — `BroadcastHub` pub/sub, `ALL` channel,
  unsubscribe, subscriber-exception drop, `WebSocketServer` push/handle.
- `test_dashboard.py` — `DashboardFeed` + `_render` figures.
- `test_cli.py` — Typer `CliRunner` over every command.
- `test_marketdata.py`, `test_portfolio.py`, `test_latency.py`,
  `test_market_impact_extra.py`, `test_risk_extra.py`,
  `test_analytics_extra.py`, `test_orderbook_extra.py`,
  `test_matching_extra.py`, `test_strategies_extra.py`,
  `test_exchange.py`, `test_exchange_risk.py`.
- `test_stress.py` — 1,000,000-order stress + deterministic-fill.
- `test_property.py` — hypothesis property tests.
- `benchmarks/test_benchmarks.py` — pytest-benchmark hot paths.

---

## 5. Linting & Typing

- **ruff:** auto-fixed 402 issues (unused imports, `isort`, `pyupgrade`,
  simplify); manually resolved the remainder (see §3) → **0 errors**.
- **black:** reformatted 37 files to line-length 100 / py313 → **clean**.
- **mypy --strict:** resolved 221 issues down to **0** on the importable
  library (88 files). Notable fixes: `StrEnum` modernization of all
  `(str, Enum)` domain enums (safe — no call site relied on
  `Enum != str` equality), generic-type-argument annotations on
  `to_dict()`/`snapshot()` methods, `no-any-return` wrapping of
  `sum`-derived arithmetic, and `Decimal | None` narrowing guards in the
  matching engine, exchange, and simulation builder.

### mypy configuration decisions

- **`tests.*` / `benchmarks.*`** — `ignore_errors = true`. Test code is
  intentionally loosely typed; kept strict typing on the library itself.
- **`dashboard.*`** — relaxed (`disallow_untyped_defs`/`calls`/`generics =
  false`). The dashboard is an optional, `_DASH_AVAILABLE`-guarded
  visualization layer, excluded from coverage.
- **`sortedcontainers.*`, `dash.*`, `plotly.*`, `hypothesis.*`** —
  `ignore_missing_imports` (no upstream stubs).
- Installed `types-PyYAML` so config loading is type-checked.

---

## 6. Remaining Technical Debt

1. **Untyped third-party boundaries.** `order_book.py` carries
   `# type: ignore[no-any-return]` at the three `SortedDict` access points
   because `sortedcontainers` ships no type stubs. A typed shim or
   `types-sortedcontainers` would remove these.
2. **Test typing.** Tests are exempt from mypy (deliberate). If stricter
   CI is desired later, add annotations incrementally.
3. **Dashboard isolation.** The optional Dash layer remains loosely
   typed by design; its runtime path is guarded behind
   `_DASH_AVAILABLE`.
4. **Determinism of market-data / strategy RNGs** is now encapsulated per
   component; a future hardening step could thread a single seeded RNG
   through the simulation for fully reproducible runs.

---

## 7. Conclusion

The simulator now passes its full test and benchmark suite with **0
failures**, **95% coverage**, and clean **ruff / black / mypy** gates.
Four genuine correctness bugs (taker-fee charging, strategy
determinism, REST error handling, WebSocket `ALL`-channel delivery) were
fixed, along with dead code and a set of latent type-safety issues. The
engine sustains **~29,400 full-stack orders/sec** under a 1,000,000-order
stress load while preserving FIFO and price-time priority.
