# BTC Race Bot — btc-race-24h-20261201-1800

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/jinan86/btc-race-bot-20261201/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/jinan86/btc-race-bot-20261201/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A trend-following trading bot for the [make.fun competition "Race a BTC trading bot live for 24 hours"](https://make.fun/bounty/btc-race-24h-20261201-1800). It trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute on-chain bars, with $1,000 of paper money. Simulation only — nothing is traded for real.

## Strategy

Slow EMA trend-following with a momentum gate, written from scratch for this race:

- **Trend filter:** fast EMA(60) vs slow EMA(240) of the 1-minute closes. Buy only while the fast EMA is above the slow EMA and the close is above the fast EMA.
- **Momentum gate:** the 60-bar return must exceed +80 bps before entering, so flat chop does not trigger entries.
- **Exits:** EMA cross back down, a 300 bps trailing stop off the peak since entry, or a 400 bps hard stop vs entry cost.
- **Sizing:** one position at a time, 100% of cash on entry; 30-bar cooldown after an exit; no new entries in the last 12 bars.

1-minute BTC noise is far larger than the ~26 bps a full-size round trip costs, so fast signals whipsaw and bleed fees — the slow filter rides the multi-hour drift instead.

## Local dev grade

Dev window (24h, 1,440 bars) via the kit's `grade-local`:

- **Net PnL: +33.659665 USDC** (return 3.37%; exact figure from `grade-local`)
- Trades: 2 (one round trip, win rate 1.0), max drawdown: 1.01%, fees: 0.81 USDC; net PnL at 2x fees: +32.83 USDC

## Files

- `main.py` — the bot (Python 3.13, stdlib only; speaks `agent-fun/bars-replay/v1` via the vendored shim)
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python SDK shim
- `LICENSE` — MIT

## Run

```sh
python3 -P -s main.py   # reads hello/batches on stdin, replies on stdout
```
