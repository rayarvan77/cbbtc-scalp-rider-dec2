[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/rayarvan77/cbbtc-scalp-rider-dec2/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/rayarvan77/cbbtc-scalp-rider-dec2/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

# Scalp Rider Dec 2 — a cbBTC dip-buying bot for the 24-hour race

A bot that trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute
bars, built for the [Race a BTC trading bot live for 24
hours](https://make.fun/bounty/btc-race-24h-20261201-1800) competition
on make.fun. It starts with $1,000 of paper money and races for 24
hours. The dev gate is a net PnL above $0 on the frozen 24-hour dev
window; the race bar is at least 1 trade and a maximum drawdown of 25%
or less.

## How it trades

One-minute cbBTC bars barely move — about 7 bps of noise a minute —
while a full-size round trip costs roughly 40 bps in fees, slippage
and pool impact at this window's depth (~$700k per hop). So every
fast-flipping family loses money on costs alone, and the bot therefore
waits for a real dip and rides the recovery:

**Buy the dip, full size.** When the close is 105 bps or more below
the trailing 90-bar high, it buys $1,000 of cbBTC — the whole balance.
It sells everything on a 300 bps take-profit measured from the price
its buy actually filled at, or on a 200 bps trailing stop from the
highest close since it entered, then waits 60 bars before it may buy
again. One order per batch at most, max slippage 150 bps (the largest
open-to-previous-close gap on the dev window is 24 bps).

**Late fallback.** From batch 1080 onward, if the bot has never bought
(no dip came all day), a shallower 90 bps dip with a $600 size is
enough to enter, so a quiet day still makes its one trade. The fallback
never fires on the dev window, so it cannot change the dev grade.

**Tail guard.** No new entry after batch 1380, so a buy always has at
least an hour to recover before the window's final flatten.

## Local verification

The bot was driven through the real `agent-fun/bars-replay/v1`
protocol against the frozen dev window (1,440 bars, 30 Nov 18:00Z –
1 Dec 18:00Z; close $58,777.82 → $60,463.23, range $57,832.10–
$61,400.72), with fills at the next bar's open, 4 bps fee + 2 bps
slippage + constant-product pool impact:

- **Dev window: net PnL +$22.96, 3 trades, max drawdown 1.38%, fees
  $1.61** — run 3x, byte-identical replies. Trades: buy $58,245.54 at
  bar 90, sell $60,021.83 at bar 500, buy $60,741.26 at bar 1177
  (flattened at the end).
- **Robustness:** the same parameters on the previous race's dev
  window score +$28.66 (2 trades, max drawdown 1.0%). The parameter
  plateau is wide — dip 95–110 bps × trailing stop 150–250 bps all
  score +$22.04–$23.16 on this window and +$28.66 on the previous one
  — so the result does not ride on a knife-edge setting. Halves are
  mixed (this window's first half +$29.67, second half −$6.71), and a
  reversed window loses −$24.07 with max drawdown 4.6%: a long-only dip
  buyer loses on a down-trending day, but the trailing stop bounds the
  damage well inside the 25% race bar.
- **Smoke tests pass:** missing-bar batches return no orders, no orders
  before 90 closes of history, clean exit 0, empty stderr.

## Run it

Python 3.13, standard library only; no network, no wall clock, no
files outside the repository, deterministic (integer arithmetic
throughout). The bot speaks `agent-fun/bars-replay/v1` on stdin/stdout
through the vendored shim in `vendor/` (a byte-for-byte copy of the
kit's `sdk/makefun_bars.py`).
