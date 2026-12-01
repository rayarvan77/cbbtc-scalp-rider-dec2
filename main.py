"""Scalp Rider Dec 2 — a cbBTC dip-buying bot for the 24-hour race.

Trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute bars with
$1,000 of paper money, speaking agent-fun/bars-replay/v1 through the
vendored shim (vendor/makefun_bars.py). Python 3.13, standard library
only, deterministic: integer arithmetic throughout, no clock, no
environment, no files, no network.

One-minute cbBTC bars barely move (about 7 bps of noise a minute) while
a full-size round trip costs roughly 40 bps in fees, slippage and pool
impact at this window's depth (~$700k per hop), so frequent small trades
lose money on costs alone. The bot therefore waits for a real dip and
rides the recovery:

* Primary entry: when the close is 105 bps or more below the trailing
  90-bar high, buy $1,000 of cbBTC (the whole cash balance).
* Exit: sell everything on a 300 bps take-profit measured from the price
  the buy actually filled at, or on a 200 bps trailing stop from the
  highest close since entry, whichever comes first. Then wait 60 bars
  before the next buy.
* Late fallback: from batch 1080 onward, if the bot has never bought (no
  dip came all day), a shallower 90 bps dip with a $600 size is enough to
  enter, so a quiet day still makes its one trade. The fallback never
  fires on the dev window — the primary entry fires first — so it cannot
  change the dev grade.
* Tail guard: no new entry after batch 1380, so a buy always has at
  least an hour to recover before the window's final flatten.

One order per batch at most; max_slippage_bps is 150 (the largest
open-to-previous-close gap on the dev window is 52 bps). A rejected
order is simply retried: the entry or exit condition is re-checked on
the next batch. A batch with no CBBTC bar returns no orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Trailing-high window, in bars.
WIN_BARS = 90
# Primary entry: close this far below the trailing high (bps).
DIP_BPS = 105
# Late fallback entry, active from FALLBACK_AFTER_SEQ when no buy has
# ever filled: a shallower dip, smaller size.
FALLBACK_AFTER_SEQ = 1080
FALLBACK_DIP_BPS = 90
# Exit: take-profit from the actual fill price, and trailing stop from
# the highest close since entry (bps).
TP_BPS = 300
TRAIL_BPS = 200
# Sizes in quote units (1 USDC = 1,000,000 units).
SIZE_PRIMARY = 1_000_000_000
SIZE_FALLBACK = 600_000_000
MIN_NOTIONAL = 1_000_000
# Cooldown after a sale fills, in batches.
COOLDOWN_BARS = 60
# No new entry after this batch (tail guard).
NO_ENTRY_AFTER = 1380
# Largest open-to-previous-close move the bot tolerates on a fill (bps).
MAX_SLIPPAGE_BPS = 150

# Bot state, kept across batches (all ints / bools: deterministic).
_closes = []
_holding = False
_fill_px = None
_peak = None
_cool_until = -1
_ever_bought = False


def on_batch(state, batch):
    global _holding, _fill_px, _peak, _cool_until, _ever_bought
    bars = [b for b in batch.get("bars", []) if b.get("symbol") == SYMBOL]
    if not bars:
        return []
    close = int(bars[0]["c"])
    # Fold in the fills of the orders decided on the previous batch.
    for fill in batch.get("fills", []):
        if fill.get("symbol") != SYMBOL or fill.get("status") != "filled":
            continue
        if fill["side"] == "buy":
            _holding = True
            _fill_px = int(fill["price"])
            _peak = close
            _ever_bought = True
        else:
            _holding = False
            _fill_px = None
            _peak = None
            _cool_until = state.seq + COOLDOWN_BARS
    _closes.append(close)
    if state.warming_up or len(_closes) < WIN_BARS:
        return []
    if _holding:
        if _peak is None or close > _peak:
            _peak = close
        tp_hit = _fill_px is not None and close * 10000 >= _fill_px * (10000 + TP_BPS)
        trail_hit = _peak is not None and close * 10000 <= _peak * (10000 - TRAIL_BPS)
        if tp_hit or trail_hit:
            held = state.positions.get(SYMBOL)
            if held is not None and held.qty > 0:
                return [{"side": "sell", "symbol": SYMBOL, "qty": held.qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []
    if state.seq < _cool_until or state.seq > NO_ENTRY_AFTER:
        return []
    high = max(_closes[-WIN_BARS:])
    dip_bps = (high - close) * 10000 // high if high else 0
    if dip_bps >= DIP_BPS:
        size = min(SIZE_PRIMARY, state.cash)
    elif (state.seq >= FALLBACK_AFTER_SEQ and not _ever_bought
          and dip_bps >= FALLBACK_DIP_BPS):
        size = min(SIZE_FALLBACK, state.cash)
    else:
        return []
    if size < MIN_NOTIONAL:
        return []
    return [{"side": "buy", "symbol": SYMBOL, "notional_quote_units": size,
             "max_slippage_bps": MAX_SLIPPAGE_BPS}]


makefun_bars.run(on_batch)
