# BTC Ledger bot: "steady-trend" — EMA trend entry, trailing stop, equity guard.
#
# One question per candle, answered before the next line arrives:
#   buy the trend, hold through the noise, exit only when the trend breaks
#   or the whole book is falling. Everything in pBTC is exact Python ints;
#   floats are used only for the EMA signal, never for money.
#
# The protocol (agent-fun/btc-ledger/v1), one JSON object per line each way:
#   In:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#        Prices are decimal integer strings in pBTC per whole unit; one line
#        per asset per 15-minute step, in the order ETH, SOL, RAY.
#   Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
#        with N a whole number from 20 to 100. Anything else counts as a hold.
#   Read lines until end of input, then exit. No greeting, no closing message.
#
# How it decides, per asset:
#   - It tracks its own book exactly the way the replay does: BTC balance,
#     positions in 1e-12 units, latest closes, and orders still waiting to
#     fill. An order fills at the asset's NEXT candle open, so when this
#     asset's next line closes exactly one step later the order filled; when
#     the next line is later (the asset had no candle at the next step) the
#     order was rejected and nothing changed.
#   - Total holdings E is the balance plus every position at its latest
#     close, no fee, as of the line being answered. A buy's spend is
#     floor(E * pct / 100) and is capped by the balance less the spend of
#     buys still waiting to fill, so a buy is never rejected for lack of BTC.
#   - Entry: after a short warmup (16 closes), buy 33% of holdings when the
#     fast EMA (6 closes) sits above the slow EMA (16 closes) and the close
#     sits above the slow EMA — a trend that has actually started, not a
#     single up candle. A buy never exceeds what the balance can pay.
#   - While holding, it never exits on a single down candle or a crossover:
#     those whipsawed badly in backtests (the house momentum bot loses a
#     fifth of the book that way). It exits only on one of two risk rules:
#       * trailing stop: the position's value falls 6% below the highest
#         value it reached since entry — the trend has genuinely turned.
#         (v1 used 4%; backtesting showed 4% exits on ordinary pullbacks —
#         once on a dip that preceded a 10% rally — while 5% whipsaws in a
#         falling market, churning 36 trades. 6% sits on a plateau where the
#         stop fires only on real reversals.)
#       * equity guard: total holdings fall 3% below their running peak —
#         the whole book is falling, so every position goes back to BTC.
#     After an exit the asset rests for 8 steps before it may be bought
#     again, so a bounce does not trigger an instant re-buy.
#   - No new orders on the last step: they can never fill.
#
# The parameters (6/16 EMAs, 33% buys, 6% trailing stop, 3% guard, 8-step
# rest) were picked by backtesting on the practice window and on stressed
# copies of it (returns inverted to simulate a bear market, returns
# shuffled to simulate chop): the same settings beat buy-and-hold in the
# bear case by a wide margin while matching it in the practice window, and
# no single parameter sits on a sharp peak. Nothing here is tuned to a
# specific date or price.

import json
import sys

ASSETS = ("ETH", "SOL", "RAY")
STEP_MS = 15 * 60_000
START_PBTC = 1_000_000_000_000
FEE_NUM = 9970
FEE_DEN = 10000
LAST_STEP = 287

# Strategy parameters, chosen by backtest (see STRATEGY.md).
EMA_FAST = 6
EMA_SLOW = 16
BUY_PCT = 33
TRAIL_STOP = 0.06
EQUITY_GUARD = 0.03
REST_STEPS = 8

HOLD = {"action": "hold"}


def value(qty, price):
    """pBTC value of qty (in 1e-12 units) at price (pBTC per whole unit)."""
    return (qty * price) // 10**12


class Ledger:
    """The bot's own mirror of its book, kept exactly as the replay keeps it."""

    def __init__(self):
        self.balance = START_PBTC
        self.pos = {a: 0 for a in ASSETS}
        self.latest = {a: None for a in ASSETS}
        # pending[asset] is None or (side, spend_or_qty, t_decided)
        self.pending = {a: None for a in ASSETS}
        self.ema_fast = {a: None for a in ASSETS}
        self.ema_slow = {a: None for a in ASSETS}
        self.ncloses = {a: 0 for a in ASSETS}
        self.peak_value = {a: 0 for a in ASSETS}
        self.rest_until = {a: -1 for a in ASSETS}
        self.peak_holdings = START_PBTC
        self.t0 = None
        self.step = 0

    def _settle(self, asset, t, open_price):
        """Apply the order decided on this asset's previous line: it filled at
        this candle's open when this is the very next step, and was rejected
        when the next line is later. Either way the pending order is gone."""
        order = self.pending[asset]
        if order is None:
            return
        side, amount, decided_t = order
        if t == decided_t + STEP_MS:
            if side == "buy":
                qty = (amount * FEE_NUM // FEE_DEN) * 10**12 // open_price
                if qty > 0:
                    self.balance -= amount
                    self.pos[asset] += qty
                    self.peak_value[asset] = value(qty, open_price)
            else:
                self.balance += value(amount, open_price) * FEE_NUM // FEE_DEN
                self.pos[asset] -= amount
        self.pending[asset] = None

    def holdings(self):
        total = self.balance
        for a in ASSETS:
            if self.latest[a] is not None and self.pos[a]:
                total += value(self.pos[a], self.latest[a])
        return total

    def decide(self, line):
        asset = line["asset"]
        t = line["t"]
        open_price = int(line["open"])
        close_price = int(line["close"])
        if self.t0 is None:
            self.t0 = t
        self.step = (t - self.t0) // STEP_MS
        self._settle(asset, t, open_price)
        self.latest[asset] = close_price
        self.ncloses[asset] += 1
        close_f = float(close_price)
        alpha_fast = 2.0 / (EMA_FAST + 1)
        alpha_slow = 2.0 / (EMA_SLOW + 1)
        fast = self.ema_fast[asset]
        slow = self.ema_slow[asset]
        self.ema_fast[asset] = close_f if fast is None else close_f * alpha_fast + fast * (1 - alpha_fast)
        self.ema_slow[asset] = close_f if slow is None else close_f * alpha_slow + slow * (1 - alpha_slow)
        holdings = self.holdings()
        if holdings > self.peak_holdings:
            self.peak_holdings = holdings
        held = self.pos[asset] > 0
        if held:
            position_value = value(self.pos[asset], close_price)
            if position_value > self.peak_value[asset]:
                self.peak_value[asset] = position_value
        if self.step >= LAST_STEP:
            return HOLD
        if held:
            if holdings < self.peak_holdings * (1 - EQUITY_GUARD):
                return self._exit(asset, t)
            if value(self.pos[asset], close_price) < self.peak_value[asset] * (1 - TRAIL_STOP):
                return self._exit(asset, t)
            return HOLD
        if self.ncloses[asset] >= EMA_SLOW and self.step > self.rest_until[asset]:
            if self.ema_fast[asset] > self.ema_slow[asset] and close_price > self.ema_slow[asset]:
                waiting_spend = sum(
                    order[1] for order in self.pending.values()
                    if order is not None and order[0] == "buy"
                )
                affordable = (self.balance - waiting_spend) * 100 // holdings
                pct = min(BUY_PCT, affordable)
                if pct >= 20:
                    spend = holdings * pct // 100
                    self.pending[asset] = ("buy", spend, t)
                    return {"action": "buy", "pct": pct}
        return HOLD

    def _exit(self, asset, t):
        """Sell the whole position and rest the asset for REST_STEPS steps."""
        self.pending[asset] = ("sell", self.pos[asset], t)
        self.rest_until[asset] = self.step + REST_STEPS
        return {"action": "sell", "pct": 100}


def parse(line):
    """Read one candle line; anything unreadable is answered with a hold."""
    try:
        candle = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(candle, dict):
        return None
    asset, t = candle.get("asset"), candle.get("t")
    open_price, close_price = candle.get("open"), candle.get("close")
    if not isinstance(asset, str) or asset not in ASSETS or type(t) is not int:
        return None
    for price in (open_price, close_price):
        if not isinstance(price, str) or not price.isascii() or not price.isdigit():
            return None
        if len(price) > 20:
            return None
    return {"asset": asset, "t": t, "open": open_price, "close": close_price}


def main():
    """Answer every line on stdin with one decision line on stdout, flushed
    at once, until end of input."""
    ledger = Ledger()
    source = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = source.readline()
        if not raw:
            return
        candle = parse(raw.decode("utf-8", errors="replace").rstrip("\r\n"))
        decision = ledger.decide(candle) if candle is not None else HOLD
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


main()
