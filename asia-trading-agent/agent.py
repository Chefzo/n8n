"""Main loop: fetch market snapshot, ask Claude, apply paper trade, repeat."""
from __future__ import annotations

import os
import signal
import sys
import time
from dataclasses import asdict

from dotenv import load_dotenv

from decision import decide
from exchange import fetch_snapshot, make_exchange
from portfolio import DEFAULT_QUOTE, Portfolio


def _bounded(action: str, size_pct: float) -> float:
    if action == "BUY":
        return max(0.0, min(20.0, size_pct))
    if action == "SELL":
        return max(0.0, min(50.0, size_pct))
    return 0.0


def run_cycle(ex, portfolio: Portfolio, symbols: list[str]) -> None:
    snapshots = {s: fetch_snapshot(ex, s) for s in symbols}
    prices = {s: snap.price for s, snap in snapshots.items()}
    equity = portfolio.equity(prices)

    print(f"\n--- cycle @ {time.strftime('%Y-%m-%d %H:%M:%S')}  equity={equity:,.2f} {DEFAULT_QUOTE} ---")

    for symbol in symbols:
        snap = snapshots[symbol]
        portfolio_state = {
            "cash": round(portfolio.cash, 2),
            "positions": {k: round(v, 8) for k, v in portfolio.positions.items()},
            "equity": round(equity, 2),
        }
        decision = decide(asdict(snap), portfolio_state)
        size = _bounded(decision["action"], float(decision["size_pct"]))
        trade = portfolio.apply(
            symbol=symbol,
            action=decision["action"],
            size_pct=size,
            price=snap.price,
            reasoning=decision["reasoning"],
        )

        usage = decision.get("_usage", {})
        print(
            f"  {symbol:<10} {decision['action']:<4} size={size:5.1f}% "
            f"conf={decision['confidence']:<6} executed={trade['executed']} "
            f"price={snap.price:,.2f} d24h={snap.change_24h_pct:+.2f}% "
            f"in={usage.get('input_tokens', 0)} out={usage.get('output_tokens', 0)} "
            f"cache_r={usage.get('cache_read_input_tokens', 0)}"
        )
        print(f"    why: {decision['reasoning']}")

    portfolio.save()


_running = True


def _stop(_signum, _frame):
    global _running
    _running = False
    print("\nShutdown requested, finishing current cycle...")


def main() -> int:
    load_dotenv()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and fill it in.", file=sys.stderr)
        return 2

    symbols_env = os.environ.get("SYMBOLS", "BTC/USDT,ETH/USDT,BNB/USDT")
    symbols = [s.strip() for s in symbols_env.split(",") if s.strip()]
    interval = int(os.environ.get("INTERVAL_SECONDS", "900"))

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    ex = make_exchange()
    portfolio = Portfolio.load()
    print(f"Loaded portfolio: cash={portfolio.cash:.2f}  positions={portfolio.positions}")
    print(f"Symbols: {symbols}   Interval: {interval}s   Sandbox: Binance testnet")

    while _running:
        try:
            run_cycle(ex, portfolio, symbols)
        except Exception as e:
            print(f"Cycle failed: {type(e).__name__}: {e}", file=sys.stderr)

        for _ in range(interval):
            if not _running:
                break
            time.sleep(1)

    return 0


if __name__ == "__main__":
    sys.exit(main())
