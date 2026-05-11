# Asia Trading Agent (paper)

A Python agent that trades USDT spot pairs against the **Binance testnet**
based on Claude's recommendation each cycle. It is paper-only: it never
touches real funds and only runs against the sandbox endpoint.

## How it works

Each cycle (default every 15 minutes), for every configured symbol:

1. Pull a market snapshot from Binance testnet (price, 24h change,
   recent 1h OHLCV) via `ccxt`.
2. Send the snapshot + current paper portfolio to Claude
   (`claude-opus-4-7`, adaptive thinking, structured JSON output).
3. Claude returns `{action, size_pct, confidence, reasoning}` constrained by
   a JSON schema. The size is clamped server-side (BUY <= 20%, SELL <= 50%).
4. The agent simulates the trade against the local `portfolio.json`.

The system prompt is held byte-stable so the second request onwards reads
the prompt from Anthropic's cache (~10x cheaper on cached tokens).

## Setup

```bash
cd asia-trading-agent
pip install -r requirements.txt
cp .env.example .env
# Edit .env:
#   ANTHROPIC_API_KEY=sk-ant-...
#   BINANCE_TESTNET_API_KEY=...       (from https://testnet.binance.vision/)
#   BINANCE_TESTNET_API_SECRET=...
```

The Binance testnet keys are free and not tied to your real Binance account.

## Run

```bash
python agent.py
```

You should see something like:

```
Loaded portfolio: cash=10000.00  positions={}
Symbols: ['BTC/USDT', 'ETH/USDT', 'BNB/USDT']   Interval: 900s   Sandbox: Binance testnet

--- cycle @ 2026-05-11 02:00:00  equity=10,000.00 USDT ---
  BTC/USDT   HOLD size=  0.0% conf=medium executed=False price=63,512.40 d24h=+0.42% in=1242 out=187 cache_r=0
    why: 24h change is mild (+0.42%) and the last 6 1h candles show no clear momentum. Default HOLD.
  ...
```

`Ctrl-C` stops the loop after the current cycle finishes.

## Run with Docker

```bash
cd asia-trading-agent
cp .env.example .env       # fill in keys
docker compose up -d --build
docker compose logs -f agent
```

The container runs as a non-root user, persists `portfolio.json` to a named
volume (`portfolio`), and reads credentials from `.env`. Stop with
`docker compose down`; the volume keeps your paper portfolio between runs.

## Config

All knobs are env vars (see `.env.example`):

| Var                          | Default                          | Notes                                                  |
| ---------------------------- | -------------------------------- | ------------------------------------------------------ |
| `SYMBOLS`                    | `BTC/USDT,ETH/USDT,BNB/USDT`     | Comma-separated, pulled fresh each cycle.              |
| `INTERVAL_SECONDS`           | `900`                            | Cycle period. 60-900 is reasonable.                    |
| `CLAUDE_EFFORT`              | `medium`                         | `low` / `medium` / `high` / `max`. Higher = more cost. |
| `SHOW_THINKING`              | `0`                              | `1` prints summarized reasoning to stdout.             |
| `PORTFOLIO_PATH`             | `portfolio.json`                 | Where the paper portfolio is persisted.                |

## Going live

Don't. Or at least, not from this code as-is. To take this to real money you
would need at minimum: live API keys (not testnet), order-type handling
(limit vs market, slippage tolerance), retries, position reconciliation
against actual exchange state, kill-switch on drawdown, monitoring, and the
appropriate regulatory posture in your jurisdiction. None of that is in this
repo, intentionally.

## Files

- `agent.py` - main loop, cycle orchestration
- `decision.py` - Claude API call with prompt caching + structured output
- `exchange.py` - ccxt wrapper pinned to Binance testnet
- `portfolio.py` - local JSON paper portfolio
- `requirements.txt`, `.env.example`
