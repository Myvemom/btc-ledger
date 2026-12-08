# STRATEGY.md — "steady-trend" bot for BTC Ledger

## The goal

Keep the most BTC. The score is final BTC × (1 − worst drawdown), so a bot
that gains 8% but suffers a 10% drawdown scores worse than one that gains 5%
with a 2% drawdown. Return matters, but giving money back matters just as
much. This bot is built around that trade-off: buy real trends, hold through
ordinary noise, and exit only when the trend has genuinely turned or the
whole book is falling.

## The market

The bot trades ETH, SOL and RAY against BTC on 15-minute candles, starting
from 1 BTC of paper money. Every trade costs 0.3% and must be at least 20%
of total holdings, and every order fills at the asset's *next* candle open —
so a decision is always one candle late, and a strategy that trades on every
candle bleeds fees and buys high / sells low. (The house momentum baseline,
which buys every up candle and sells every down candle, finishes the
practice window at 0.79 BTC with a 21% drawdown.)

## How it decides

The bot keeps its own mirror of its book, exactly as the replay does: BTC
balance, positions in 1e-12 units, latest closes, and orders still waiting
to fill. Total holdings E is the balance plus every position at its latest
close, no fee, as of the line being answered.

1. **Entry — EMA trend, after a warmup.** After 16 closes, it buys 33% of
   holdings when the fast EMA (6 closes) sits above the slow EMA (16 closes)
   and the close sits above the slow EMA. A single up candle is not enough;
   the trend has to have started. A buy is capped by what the balance can
   actually pay (balance less the spend of buys still waiting to fill), so a
   buy is never rejected for lack of BTC. No new orders on the last step —
   they can never fill.
2. **No exit on noise.** While holding, it never sells on a down candle or
   an EMA crossover. Backtests showed those exits whipsaw: they cost the
   practice window's upside and most of the book in choppy markets.
3. **Trailing stop — 6% off the position's peak value.** The position is
   sold (100%) only when its value falls 6% below the highest value it
   reached since entry. v1 used 4%; backtesting showed 4% exits on ordinary
   pullbacks — once on a dip that preceded a 10% rally — while 5% whipsaws
   in a falling market, churning 36 trades. 6% sits on a plateau (5.5%–10%
   all behave identically) where the stop fires only on real reversals.
4. **Equity guard — 3% off the book's peak.** When total holdings fall 3%
   below their running peak, every position is sold back to BTC. This is
   what caps the worst drawdown when the whole market turns: in a simulated
   bear market (practice returns inverted) the bot finishes at 0.97 BTC
   with a 3.9% drawdown, while buy-and-hold finishes at 0.91 BTC with a
   10% drawdown.
5. **Rest after an exit.** After selling, an asset rests for 8 steps (2
   hours) before it may be bought again, so a bounce does not trigger an
   instant re-buy.

## Money handling

All amounts are exact Python integers in pBTC; floats are used only for the
EMA signal, never for money. A buy's spend is floor(E × pct / 100); a fill
deducts the spend and buys floor(floor(spend × 9970 / 10000) × 10^12 / open)
units at the next open; a sell's proceeds are floor(value × 9970 / 10000).
The bot is fully deterministic — no randomness, no wall-clock, no network —
so its two graded runs give identical decisions on every line.

## Backtest results (practice window, 288 steps, 1–4 Dec 2026)

| Strategy | Final BTC | Worst DD | Score | Trades |
|---|---:|---:|---:|---:|
| steady-trend (this bot, v2) | 1.0888 | 2.47% | **1.0619** | 3 |
| buy-and-hold, 33% each asset | 1.0809 | 2.45% | 1.0544 | 3 |
| buy-and-hold ETH only | 1.0886 | 1.81% | 1.0689 | 1 |
| hold (never trades) | 1.0000 | 0.00% | 1.0000 | 0 |
| house momentum baseline | 0.7880 | 21.20% | 0.6209 | 440 |

Stress tests of the same settings: inverted returns (bear market) score
0.9298 vs buy-and-hold's 0.8208; shuffled returns (chop) score 1.0423 vs
1.0534. The edge over buy-and-hold is the risk control, not the entries —
and it is what protects the entry if the final window (11–14 Dec 2026)
turns out to be a falling market instead of a rising one.

## Known weaknesses

- The bot enters only after a 16-close warmup, so it misses the first ~4
  hours of a trend that starts at the open.
- With 33% per asset it can hold at most three positions, and the third
  buy is capped by whatever balance is left — if two assets signal first,
  the third may get less than 33%.
- The 6% trailing stop is wide: in a fast crash a position can lose close
  to 6% before the stop fires (the 3% equity guard is the backstop).
- The strategy was tuned on one 3-day practice window plus synthetic
  stress copies of it; the final window is a different 3 days and may
  behave differently. The parameters were chosen on plateaus, not peaks,
  to limit that risk.
