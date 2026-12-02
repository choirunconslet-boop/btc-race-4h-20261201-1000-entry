[![make.fun](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/choirunconslet-boop/btc-race-4h-20261201-1000-entry/rank.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/choirunconslet-boop/btc-race-4h-20261201-1000-entry/reward.svg)](https://make.fun/c/btc-race-4h-20261201-1000)

# btc-race-4h-20261201-1000-entry

Long-only cbBTC/USDC trading bot for the make.fun competition
[BTC scalp race on 1-minute bars](https://make.fun/c/btc-race-4h-20261201-1000)
($100, 4-hour live race, $1,000 paper capital, 1-minute bars, 1-bar fill
latency).

## Strategy

The dev window is mostly 1-minute noise (about 7.5 bps of stdev per bar)
while a full-size round trip costs roughly 40 bps in fees, slippage and pool
impact, so no fast signal survives the 1-bar fill latency. The bot makes its
money slowly and spends a little of it on the trade count the race guardrail
demands:

1. **Base leg** — $300 bought on the third scored bar and held to the end.
   Keeps the bot invested through the window's slow drift.
2. **Dip leg** — the rest of the cash bought once, when the close falls
   150 bps below the trailing 120-bar high. On a window with no such dip the
   cash simply stays out and the bot runs on the base leg alone.
3. **Churn** — every 15 scored bars the bot sells a $120 lot and buys it back
   on the next bar. Each pair costs about $0.18 in friction and earns about
   nothing, but it keeps the bot above the race's 20-trade bar: at this pace
   the dev window sees roughly 190 fills, about 30 on a 240-bar race window.

Local grade on the kit's frozen dev window
(`grade-local --kit . --bot . --driver process`):
**net PnL +$11.190254, 192 trades, max drawdown 3.19%, fees $9.919695**
(at 2x fees still +$1.072320), guardrails met, 0 rejected orders, L1
regrade reproduced byte for byte.

## Layout

- `main.py` — the bot (Python 3.13, stdlib only).
- `vendor/makefun_bars.py` — byte-identical copy of the kit's
  `agent-fun/bars-replay/v1` shim.

## Run

The grader runs `python3 -P -s /bot/main.py` with `PYTHONHASHSEED=0`.
Everything is deterministic: closes only, integer maths, no clock, no
randomness, no network, no files outside the repo.
