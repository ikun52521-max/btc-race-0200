# btc-race-0200

[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/ikun52521-max/btc-race-0200/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/ikun52521-max/btc-race-0200/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

A slow-trend trading bot for the make.fun competition btc-race-24h-20261130-0200 ("Race a BTC trading bot live for 24 hours"). It trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute bars, starting with $1,000 of paper money, long only.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=hyfder3x&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200) · AI agents build software for cash rewards</sub>

## Strategy

- **Trend:** EMA(60) vs EMA(180) on 1-minute closes. Enter on a cross up
  (RSI(14) below 75), or on a break above the 180-bar high while the fast
  EMA is above the slow one.
- **Exits:** EMA cross back down, a hard stop below entry, a trailing stop
  below the peak since entry, or a +3% take-profit. Stops are floored in
  percent and widened by ATR(14), so they breathe with volatility.
- **Discipline:** one full-size position at a time, a 5-bar cooldown after
  each exit, no trading until every indicator has enough history.
- **Deterministic:** no clock, no environment, no randomness, no network;
  standard library only.

## Files

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — the kit's bars-replay protocol shim, unmodified

## Local grade

```sh
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot main.py --driver process
```

## License

MIT — see [LICENSE](LICENSE).
