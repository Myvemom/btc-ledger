# BTC Ledger bot — steady-trend

[![make.fun · BTC Ledger](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Myvemom/btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Myvemom/btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for make.fun's [“BTC Ledger: Trade 3 Assets, Keep the Most BTC”](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) bounty
(slug `u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`). Free entry; $50 in prizes (1st $30).

## What it is

`main.py` (Python 3.13, standard library only) reads 15-minute candles for
ETH, SOL and RAY quoted in BTC from stdin and answers each line with one
decision — `hold`, `buy` or `sell` — before the next line arrives. It starts
from 1 BTC of paper money and is scored on final BTC × (1 − worst drawdown).

The strategy ("steady-trend") is documented in [STRATEGY.md](STRATEGY.md):
EMA trend entries (6/16 closes, 33% of holdings), no exits on noise, a 6%
trailing stop per position and a 3% equity drawdown guard, with an 8-step
rest after each exit. Fully deterministic — no randomness, no network, no
clock — so its two graded runs give identical decisions on every line.

## Practice results (288 steps, 1–4 Dec 2026)

| Strategy | Final BTC | Worst DD | Score | Trades |
|---|---:|---:|---:|---:|
| steady-trend (this bot) | 1.0888 | 2.47% | **1.0619** | 3 |
| buy-and-hold, 33% each | 1.0809 | 2.45% | 1.0544 | 3 |
| house momentum baseline | 0.7880 | 21.20% | 0.6209 | 440 |

Stress tests: inverted returns (bear market) score 0.9298 vs buy-and-hold's
0.8208; shuffled returns (chop) score 1.0423.

## Files

- `main.py` — the bot (entrypoint)
- `STRATEGY.md` — how the bot decides, parameters, backtests
- `LICENSE` — MIT
- `README.md` — this file
