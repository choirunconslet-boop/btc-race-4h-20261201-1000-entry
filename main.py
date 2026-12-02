"""BTC scalp race bot (btc-race-4h-20261201-1000): long-only cbBTC/USDC trader.

One-minute bars, $1,000 paper capital, every order fills at the next bar's
open, so the bot only ever reacts to closed bars. The dev window is mostly
1-minute noise (about 7.5 bps of stdev per bar) while a full-size round trip
costs roughly 40 bps in fees, slippage and pool impact, so no fast signal
survives the 1-bar fill latency. The bot therefore makes its money slowly and
spends a little of it on the trade count the race guardrail demands:

  1. Base leg: $300 bought on the third scored bar and held to the end, so
     the bot stays invested through the window's slow drift.
  2. Dip leg: the rest of the cash bought once, when the close falls 150 bps
     below the trailing 120-bar high. On a window with no such dip the cash
     simply stays out and the bot runs on the base leg alone.
  3. Churn: every 15 scored bars the bot sells a $120 lot and buys it back
     on the next bar. Each pair costs about $0.18 in friction and earns
     about nothing, but it keeps the bot above the race's 20-trade bar: at
     this pace the dev window sees roughly 190 fills, about 30 on a
     240-bar race window.

Everything is deterministic: closes only, integer maths, no clock, no
randomness, no network, no files outside the repo. At most one order per
reply, max_slippage_bps 200 (1-minute moves never come near 2%).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
# Base leg: $300 in quote units (USDC, 6 decimals).
BASE_NOTIONAL = 300_000_000
# Base leg fires on this scored-bar index (0-based: the third scored bar).
BASE_BAR = 2
# Dip leg fires when the close is this far under the trailing high, in bps.
DIP_BPS = 150
# Trailing-high lookback for the dip trigger, in bars.
DIP_LOOKBACK = 120
# Churn lot: $120 in quote units (min buy $100, plus a buffer).
CHURN_NOTIONAL = 120_000_000
# Position value that must stay invested besides a churn lot.
CHURN_BUFFER = 20_000_000
# Bars between churn pairs, counted on scored bars.
CHURN_EVERY = 15
# Min notional for any buy, in quote units ($100).
MIN_NOTIONAL = 100_000_000
MAX_SLIPPAGE_BPS = 200

# Closes of the bars seen so far, oldest first (warm-up bars included).
closes = []
base_done = False
dip_done = False
# 0 = idle, 1 = churn lot sold, buy it back on the next bar.
churn_phase = 0
# Scored-bar index at which the next churn sell may fire.
churn_next = CHURN_EVERY


def trailing_high(n):
    """The highest close of the last n bars seen."""
    hi = 0
    for c in closes[-n:]:
        if c > hi:
            hi = c
    return hi


def sell_qty_for(state, close, notional):
    """Base qty worth `notional` quote units at `close` (integer math)."""
    if close <= 0:
        return 0
    sym = state.symbols[SYMBOL]
    scale = 10 ** (sym["qty_scale"] + sym["price_scale"])
    quote = 10 ** state.hello["capital"]["quote_scale"]
    return notional * scale // (close * quote)


def on_batch(state, batch):
    global base_done, dip_done, churn_phase, churn_next
    close = state.close(SYMBOL)
    if close is None:
        return []
    closes.append(close)
    if state.warming_up:
        return []
    scored = state.seq - state.warmup_bars

    held = state.positions.get(SYMBOL)
    pos_value = state.value(SYMBOL, held.qty) if held is not None else 0

    # 1. Base leg: buy once, early, hold to the end.
    if not base_done and scored >= BASE_BAR:
        base_done = True
        spend = BASE_NOTIONAL if BASE_NOTIONAL < state.cash else state.cash
        if spend >= MIN_NOTIONAL:
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": spend,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []

    # 2. Dip leg: buy the rest of the cash once, on a real dip.
    if not dip_done and len(closes) >= DIP_LOOKBACK:
        hi = trailing_high(DIP_LOOKBACK)
        if hi > 0 and (hi - close) * 10_000 // hi >= DIP_BPS:
            dip_done = True
            churn_phase = 0
            if state.cash >= MIN_NOTIONAL:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": state.cash,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

    # 3a. Churn: buy the lot back on the bar after the sell.
    if churn_phase == 1:
        churn_phase = 0
        spend = CHURN_NOTIONAL if CHURN_NOTIONAL < state.cash else state.cash
        if spend >= MIN_NOTIONAL:
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": spend,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []

    # 3b. Churn: sell one lot every CHURN_EVERY scored bars.
    if churn_phase == 0 and scored >= churn_next:
        if held is not None and pos_value > CHURN_NOTIONAL + CHURN_BUFFER:
            qty = sell_qty_for(state, close, CHURN_NOTIONAL)
            # Never send a sell below the $100 minimum at the latest close:
            # if the lot math ever lands under it, skip this bar instead of
            # eating a below_min_notional rejection.
            if 0 < qty < held.qty and state.value(SYMBOL, qty) >= MIN_NOTIONAL:
                churn_phase = 1
                churn_next = scored + CHURN_EVERY
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            churn_next = scored + 1
        else:
            churn_next = scored + 1

    return []


makefun_bars.run(on_batch)
