"""BTC trend bot for make.fun btc-race-24h-20261201-1800.

Protocol: agent-fun/bars-replay/v1. The harness sends one hello, then one
batch per minute bar (each batch carries the bar that just closed, the fills
of the orders decided on the previous batch, and the account), then done.
This bot answers every batch with exactly one reply echoing its seq,
carrying zero or one order.

Strategy (written from scratch for this race):
  * Trend filter: slow EMA pair of the 1-minute closes. Only buy while
    the fast EMA sits above the slow EMA and the close sits above the
    fast EMA, with positive medium-term momentum. The spans are long
    (hours, not minutes): 1-minute BTC noise is far larger than the
    ~26 bps a full-size round trip costs, so fast signals whipsaw and
    bleed fees, while a slow filter rides the multi-hour drift.
  * Momentum gate: the return over the last 60 bars must clear a clear
    positive threshold, so flat chop does not trigger entries.
  * Exits: EMA cross back down, a wide trailing stop measured from the
    highest close seen since entry, or a hard stop measured from the
    entry cost. One position at a time, full size (100% of cash) on
    entry, so a winning trend is ridden with the whole paper bankroll.
  * Cooldown after an exit, and no new entries in the last few bars of the
    window (a late entry would just pay the round-trip cost to be flattened).

Everything is deterministic: only the closes from the batches feed the
indicators, no clock, no network, no files, no environment reads.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- tunable parameters (calibrated on the dev window) ---
FAST_SPAN = 60          # fast EMA length in bars (~1 hour)
SLOW_SPAN = 240         # slow EMA length in bars (~4 hours)
MOM_LOOKBACK = 60       # bars for the momentum gate
MOM_ENTER_BPS = 80      # min 60-bar return to enter (basis points)
MOM_EXIT_BPS = -500     # 60-bar return below this exits (crash guard only)
TRAIL_BPS = 300         # trailing stop: exit if close falls this far below peak
STOP_BPS = 400          # hard stop: exit if close falls this far below entry cost
COOLDOWN_BARS = 30      # bars to wait after an exit before re-entering
WARMUP_BARS = 50        # bars of history needed before any signal
TAIL_BARS = 12          # no new entries in the last N bars of the window
MAX_SLIPPAGE_BPS = 200  # generous vs the ~26 bps round-trip cost
TOTAL_BARS = 1440       # bars in the 24h window


class TrendBot:
    def __init__(self):
        self.closes = []        # float closes, oldest first
        self.ema_fast = None
        self.ema_slow = None
        self.entry_cost = None  # cost per unit (quote units) of current position
        self.peak = None        # highest close since entry
        self.cooldown_until = -1
        self.n_bars = 0

    def _update_indicators(self, close):
        self.closes.append(close)
        if self.ema_fast is None:
            self.ema_fast = close
            self.ema_slow = close
        else:
            kf = 2.0 / (FAST_SPAN + 1.0)
            ks = 2.0 / (SLOW_SPAN + 1.0)
            self.ema_fast += kf * (close - self.ema_fast)
            self.ema_slow += ks * (close - self.ema_slow)

    def _momentum_bps(self):
        if len(self.closes) <= MOM_LOOKBACK:
            return 0.0
        old = self.closes[-MOM_LOOKBACK - 1]
        new = self.closes[-1]
        if old <= 0:
            return 0.0
        return (new / old - 1.0) * 10000.0

    def on_batch(self, state, batch):
        bar = None
        for b in batch.get("bars", []):
            if b.get("symbol") == SYMBOL:
                bar = b
                break
        if bar is None:
            return []
        close = float(int(bar["c"]))
        self.n_bars += 1
        self._update_indicators(close)

        if state.warming_up:
            return []

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0

        # Track entry cost / peak from the harness account (authoritative).
        if qty > 0:
            if self.entry_cost is None:
                self.entry_cost = holding.cost / qty if qty else close
            if self.peak is None or close > self.peak:
                self.peak = close
        else:
            self.entry_cost = None
            self.peak = None

        if self.n_bars < WARMUP_BARS:
            return []

        mom = self._momentum_bps()
        trend_up = self.ema_fast > self.ema_slow and close > self.ema_fast
        trend_down = self.ema_fast < self.ema_slow

        if qty > 0:
            # --- exit logic ---
            exit_now = False
            if trend_down:
                exit_now = True
            elif mom < MOM_EXIT_BPS:
                exit_now = True
            elif self.peak is not None and close < self.peak * (1.0 - TRAIL_BPS / 10000.0):
                exit_now = True
            elif self.entry_cost is not None and close < self.entry_cost * (1.0 - STOP_BPS / 10000.0):
                exit_now = True
            if exit_now:
                self.cooldown_until = self.n_bars + COOLDOWN_BARS
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        # --- entry logic (flat) ---
        if self.n_bars <= self.cooldown_until:
            return []
        if self.n_bars > TOTAL_BARS - TAIL_BARS:
            return []
        if trend_up and mom > MOM_ENTER_BPS:
            cash = state.cash
            if cash > 1_000_000:  # min notional $1, keep a dust margin
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": cash,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


def main():
    bot = TrendBot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
