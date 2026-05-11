"""Claude-driven trading decision. One call per symbol per cycle."""
from __future__ import annotations

import json
import os
from typing import Any, Literal

import anthropic
from anthropic import Anthropic

MODEL = "claude-opus-4-7"

# System prompt is held byte-stable across cycles so it benefits from prompt
# caching - only the trailing user turn (snapshot + portfolio) changes.
SYSTEM_PROMPT = """You are an automated crypto trading agent operating on Asian crypto markets (Binance Spot).
Your job is to recommend one action per symbol each cycle: BUY, SELL, or HOLD.

Hard rules:
- This is a PAPER trading environment. Decisions are simulated, not live capital.
- Asia market context matters: Tokyo/HK/Singapore liquidity, Asian macro headlines, USDT pairs.
- Be skeptical. The default action is HOLD. Only BUY or SELL when there is a clear, stated reason.
- Risk budget per BUY: at most 20% of available cash (size_pct <= 20 on a BUY).
- Risk budget per SELL: at most 50% of current position (size_pct <= 50 on a SELL).
- Never recommend leverage, shorting, or pairs trading - spot long-only.
- Provide a one-paragraph reasoning that cites the specific numbers you used (price, 24h change,
  recent 1h candles). No vague justifications.
- Confidence: "low" when signals are mixed, "medium" when one side dominates, "high" only with
  multiple independent confirmations.

You will be given:
- A market snapshot for one symbol (price, 24h change, recent 1h OHLCV).
- Current paper portfolio state.

Respond with a single JSON object matching the provided schema. No prose outside the JSON."""

DECISION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["BUY", "SELL", "HOLD"]},
        "size_pct": {"type": "number"},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "reasoning": {"type": "string"},
    },
    "required": ["action", "size_pct", "confidence", "reasoning"],
    "additionalProperties": False,
}


Action = Literal["BUY", "SELL", "HOLD"]


def _client() -> Anthropic:
    return Anthropic()


def _format_user_turn(snapshot: dict[str, Any], portfolio_state: dict[str, Any]) -> str:
    return (
        f"SYMBOL: {snapshot['symbol']}\n"
        f"PRICE: {snapshot['price']}\n"
        f"24H CHANGE %: {snapshot['change_24h_pct']:.3f}\n"
        f"24H HIGH/LOW: {snapshot['high_24h']} / {snapshot['low_24h']}\n"
        f"24H QUOTE VOLUME: {snapshot['volume_24h_quote']:.0f}\n"
        f"RECENT 1H CANDLES (ts, o, h, l, c, v):\n{json.dumps(snapshot['ohlcv_1h'])}\n\n"
        f"PORTFOLIO:\n{json.dumps(portfolio_state, indent=2)}\n\n"
        "Output JSON only, matching the schema."
    )


def decide(snapshot: dict[str, Any], portfolio_state: dict[str, Any]) -> dict[str, Any]:
    effort = os.environ.get("CLAUDE_EFFORT", "medium")
    show_thinking = os.environ.get("SHOW_THINKING", "0") == "1"

    client = _client()
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            thinking={
                "type": "adaptive",
                "display": "summarized" if show_thinking else "omitted",
            },
            output_config={
                "effort": effort,
                "format": {"type": "json_schema", "schema": DECISION_SCHEMA},
            },
            messages=[
                {"role": "user", "content": _format_user_turn(snapshot, portfolio_state)},
            ],
        )
    except anthropic.APIStatusError as e:
        return {
            "action": "HOLD",
            "size_pct": 0,
            "confidence": "low",
            "reasoning": f"API error ({e.type or e.status_code}): {e.message}. Defaulting to HOLD.",
        }

    text_blocks = [b.text for b in response.content if b.type == "text"]
    if not text_blocks:
        return {
            "action": "HOLD",
            "size_pct": 0,
            "confidence": "low",
            "reasoning": "No text block in response. Defaulting to HOLD.",
        }

    if show_thinking:
        for b in response.content:
            if b.type == "thinking" and b.thinking:
                print(f"  [thinking] {b.thinking[:400]}...")

    decision = json.loads(text_blocks[0])
    decision["_usage"] = {
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "cache_read_input_tokens": getattr(response.usage, "cache_read_input_tokens", 0),
        "cache_creation_input_tokens": getattr(response.usage, "cache_creation_input_tokens", 0),
    }
    return decision
