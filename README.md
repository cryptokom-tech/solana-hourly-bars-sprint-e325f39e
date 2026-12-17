# Solana Hourly Bars Sprint — trend-gated dip buyer

[![make.fun · u-tidy-panda-57-1115-free-solana-e325f39e](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/cryptokom-tech/solana-hourly-bars-sprint-e325f39e/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/cryptokom-tech/solana-hourly-bars-sprint-e325f39e/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Entry for the [Free Solana Hourly Bars Sprint](https://make.fun/c/u-tidy-panda-57-1115-free-solana-e325f39e)
(make.fun, $2.01 pot, top 10 paid): a Python paper-trading bot on 72h of
Solana hourly bars. It buys 7-hour washouts at 25% of equity — skipping
dips inside a 24-hour slide of −12% or worse — and sells the bounce at
+3%, with a small 5% probe on the deepest mild dipper so it keeps trading
through quiet tape.

- `main.py` — the entry (stdlib only, speaks `agent-fun/bars-replay/v1`
  through the kit's shim in `vendor/`).
- `STRATEGY.md` — the design, measurements, and what was rejected.
- `vendor/makefun_bars.py` — the kit's Python shim, copied unchanged.

Dev-window result (offline replay, same fill model as the grader):
**+$850.28 net PnL, 48 trades, 3.9% max drawdown** (buy-and-hold: −$869.34).
