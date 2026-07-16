"""Enumerations for QuantX HFT Simulator domain models."""

from __future__ import annotations

from enum import StrEnum


class OrderSide(StrEnum):
    """Order side (buy or sell)."""

    BUY = "BUY"
    SELL = "SELL"


class OrderType(StrEnum):
    """Order type classification."""

    LIMIT = "LIMIT"
    MARKET = "MARKET"
    STOP = "STOP"
    STOP_LIMIT = "STOP_LIMIT"
    IOC = "IOC"
    FOK = "FOK"


class TimeInForce(StrEnum):
    """Time in force specification."""

    GTC = "GTC"  # Good Till Cancel
    IOC = "IOC"  # Immediate Or Cancel
    FOK = "FOK"  # Fill Or Kill
    DAY = "DAY"  # Day order
    GTD = "GTD"  # Good Till Date


class OrderStatus(StrEnum):
    """Order status after processing."""

    NEW = "NEW"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    PENDING = "PENDING"


class MarketStatus(StrEnum):
    """Exchange market status."""

    PRE_OPEN = "PRE_OPEN"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    HALTED = "HALTED"
    AUCTION = "AUCTION"
    CIRCUIT_BREAKER = "CIRCUIT_BREAKER"


class TradeSide(StrEnum):
    """Trade aggressor side."""

    BUY = "BUY"
    SELL = "SELL"
    UNKNOWN = "UNKNOWN"


class Exchange(StrEnum):
    """Supported exchanges."""

    NASDAQ = "NASDAQ"
    CME = "CME"
    BINANCE = "BINANCE"
    COINBASE = "COINBASE"


class AssetClass(StrEnum):
    """Asset class classification."""

    EQUITY = "EQUITY"
    FUTURE = "FUTURE"
    CRYPTO = "CRYPTO"
    OPTION = "OPTION"
