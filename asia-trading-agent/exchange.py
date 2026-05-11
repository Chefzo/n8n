"""Thin ccxt wrapper pinned to Binance Spot Testnet (paper trading only)."""
from __future__ import annotations

import os
from dataclasses import dataclass

import ccxt


@dataclass
class MarketSnapshot:
    symbol: str
    price: float
    change_24h_pct: float
    high_24h: float
    low_24h: float
    volume_24h_quote: float
    ohlcv_1h: list[list[float]]


def make_exchange() -> ccxt.binance:
    api_key = os.environ.get("BINANCE_TESTNET_API_KEY", "")
    api_secret = os.environ.get("BINANCE_TESTNET_API_SECRET", "")
    ex = ccxt.binance(
        {
            "apiKey": api_key,
            "secret": api_secret,
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        }
    )
    ex.set_sandbox_mode(True)
    return ex


def fetch_snapshot(ex: ccxt.binance, symbol: str) -> MarketSnapshot:
    ticker = ex.fetch_ticker(symbol)
    ohlcv = ex.fetch_ohlcv(symbol, timeframe="1h", limit=24)
    return MarketSnapshot(
        symbol=symbol,
        price=float(ticker["last"]),
        change_24h_pct=float(ticker.get("percentage") or 0.0),
        high_24h=float(ticker.get("high") or 0.0),
        low_24h=float(ticker.get("low") or 0.0),
        volume_24h_quote=float(ticker.get("quoteVolume") or 0.0),
        ohlcv_1h=ohlcv,
    )
