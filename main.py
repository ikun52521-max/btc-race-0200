"""Slow-trend BTC bot for agent-fun/bars-replay/v1 (make.fun btc-race-24h-20261130-0200).

Strategy (written from scratch for this competition):
  * One asset, CBBTC, long only, $1,000 paper USDC, no leverage.
  * Trend: EMA(60) vs EMA(180) on 1-minute closes. A cross up is the primary
    entry; a break above the 180-bar high while the fast EMA is above the
    slow one is a second entry. Both need a healthy (not overbought) RSI(14).
  * Exits: EMA cross back down, a hard stop below the entry, a trailing stop
    below the peak since entry, or a 3% take-profit. Stops are floored in
    percent and widened by ATR(14), so they breathe with volatility instead
    of choking on noise.
  * One full-size position at a time, a short cooldown after each exit, and
    no trading until enough bars exist to compute every indicator.
  * Fully deterministic: no clock, no environment, no randomness, no network.

Why slow: on 1-minute bars the fast EMA crosses whipsaw (a round trip costs
~26 bps in fees, slippage and impact), while the multi-hour legs in the dev
window are what pay. Every parameter was checked for sign stability across
neighbouring values on the dev window before being fixed here.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- Strategy parameters (robust values, checked across neighbours) ---
FAST_EMA = 60          # fast trend length, bars
SLOW_EMA = 180         # slow trend length, bars
BREAKOUT_BARS = 180    # Donchian high lookback, bars
RSI_LEN = 14           # RSI length, bars
RSI_ENTRY_CAP = 75     # never chase an entry above this RSI
ATR_LEN = 14           # ATR length, bars
TAKE_PROFIT = 0.03     # exit at +3% from entry
STOP_FLOOR = 0.012     # hard stop at least 1.2% below entry
STOP_ATR_MULT = 2.0    # ... widened to 2x ATR when volatility is higher
TRAIL_FLOOR = 0.010    # trailing stop at least 1.0% below the peak
TRAIL_ATR_MULT = 1.5   # ... widened to 1.5x ATR when volatility is higher
COOLDOWN_BARS = 10     # bars to wait after an exit before re-entering; the
                        # move that just stopped out usually whipsaws for a
                        # few minutes, so 5 bars re-entered the same chop
VOLATILITY_CAP = 0.005  # skip entries when ATR(14) tops 0.5%/bar: breakouts
                        # printed during a volatility spike are usually
                        # fakeouts, and the stop would be wider than the
                        # move is worth chasing
MAX_SLIPPAGE_BPS = 50  # orders rejected if the fill would move further

WARMUP = max(SLOW_EMA, BREAKOUT_BARS) + 5


class TrendBot:
    """Keeps the indicator state; one instance per run, no shared state."""

    def __init__(self):
        self.closes = []          # raw close prices, oldest first
        self.last_bar_t = None    # t of the last bar folded in
        self.entry_price = 0.0    # raw price paid for the open position
        self.peak_price = 0.0     # highest raw close since entry
        self.last_exit_bar = -10 ** 9

    # -- indicators, all on raw integer closes (ratios are scale-free) --
    @staticmethod
    def _ema(values, length):
        k = 2.0 / (length + 1)
        out = []
        e = None
        for v in values:
            e = float(v) if e is None else v * k + e * (1.0 - k)
            out.append(e)
        return out

    @staticmethod
    def _rsi(values, length):
        if len(values) <= length:
            return 50.0
        gains = 0.0
        losses = 0.0
        for i in range(len(values) - length, len(values)):
            d = values[i] - values[i - 1]
            if d > 0:
                gains += d
            else:
                losses -= d
        if losses == 0:
            return 100.0
        if gains == 0:
            return 0.0
        return 100.0 - 100.0 / (1.0 + (gains / length) / (losses / length))

    @staticmethod
    def _atr(values, length):
        if len(values) < 2:
            return 0.0
        window = values[-length - 1:]
        total = 0.0
        for i in range(1, len(window)):
            total += abs(window[i] - window[i - 1]) / float(window[i - 1])
        return total / (len(window) - 1)

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []
        # Only fold a bar once: a batch with no new CBBTC bar re-sends the old one.
        if self.last_bar_t == state.t:
            return []
        self.last_bar_t = state.t
        self.closes.append(int(bar["c"]))
        n = len(self.closes)
        if n <= WARMUP:
            return []

        closes = self.closes
        fast = self._ema(closes, FAST_EMA)
        slow = self._ema(closes, SLOW_EMA)
        rsi = self._rsi(closes, RSI_LEN)
        atr = self._atr(closes, ATR_LEN)
        price = float(closes[-1])
        holding = state.positions.get(SYMBOL)

        if holding is not None and holding.qty > 0:
            # --- exits, decided on this bar, filled at the next bar's open ---
            stop = self.entry_price * (1.0 - max(STOP_FLOOR, STOP_ATR_MULT * atr))
            trail = self.peak_price * (1.0 - max(TRAIL_FLOOR, TRAIL_ATR_MULT * atr))
            cross_down = fast[-2] >= slow[-2] and fast[-1] < slow[-1]
            take_profit = price >= self.entry_price * (1.0 + TAKE_PROFIT)
            if cross_down or price <= stop or price <= trail or take_profit:
                self.last_exit_bar = n
                self.entry_price = 0.0
                self.peak_price = 0.0
                return [{
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": holding.qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
            if price > self.peak_price:
                self.peak_price = price
            return []

        # --- entries: flat, cooled down, trend confirmed ---
        if n - self.last_exit_bar < COOLDOWN_BARS:
            return []
        cross_up = fast[-2] <= slow[-2] and fast[-1] > slow[-1]
        breakout = price > max(closes[-BREAKOUT_BARS - 1:-1]) and fast[-1] > slow[-1]
        if (cross_up or breakout) and rsi < RSI_ENTRY_CAP and atr <= VOLATILITY_CAP and state.cash >= 1_000_000:
            self.entry_price = price
            self.peak_price = price
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": state.cash,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        return []


def main():
    bot = TrendBot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
