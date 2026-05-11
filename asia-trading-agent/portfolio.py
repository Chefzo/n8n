"""Local JSON-backed paper-trading portfolio. No real funds are touched."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_QUOTE = "USDT"
DEFAULT_STARTING_CASH = 10_000.0
STATE_PATH = Path(os.environ.get("PORTFOLIO_PATH", "portfolio.json"))


@dataclass
class Portfolio:
    cash: float = DEFAULT_STARTING_CASH
    positions: dict[str, float] = field(default_factory=dict)
    trades: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def load(cls) -> "Portfolio":
        if STATE_PATH.exists():
            data = json.loads(STATE_PATH.read_text())
            return cls(
                cash=data["cash"],
                positions=data.get("positions", {}),
                trades=data.get("trades", []),
            )
        return cls()

    def save(self) -> None:
        STATE_PATH.write_text(
            json.dumps(
                {"cash": self.cash, "positions": self.positions, "trades": self.trades},
                indent=2,
            )
        )

    def base_of(self, symbol: str) -> str:
        return symbol.split("/")[0]

    def equity(self, prices: dict[str, float]) -> float:
        held = sum(qty * prices.get(f"{base}/{DEFAULT_QUOTE}", 0.0)
                   for base, qty in self.positions.items())
        return self.cash + held

    def apply(self, symbol: str, action: str, size_pct: float, price: float, reasoning: str) -> dict[str, Any]:
        base = self.base_of(symbol)
        held = self.positions.get(base, 0.0)
        trade: dict[str, Any] = {
            "ts": int(time.time()),
            "symbol": symbol,
            "action": action,
            "size_pct": size_pct,
            "price": price,
            "reasoning": reasoning,
            "executed": False,
        }

        if action == "BUY" and size_pct > 0 and self.cash > 0:
            spend = self.cash * (size_pct / 100.0)
            qty = spend / price
            self.cash -= spend
            self.positions[base] = held + qty
            trade.update(executed=True, qty=qty, notional=spend)
        elif action == "SELL" and size_pct > 0 and held > 0:
            qty = held * (size_pct / 100.0)
            proceeds = qty * price
            self.cash += proceeds
            self.positions[base] = held - qty
            trade.update(executed=True, qty=qty, notional=proceeds)
        # HOLD or no-op falls through with executed=False

        self.trades.append(trade)
        return trade
