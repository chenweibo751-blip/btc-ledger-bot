#!/usr/bin/env python3
# BTC Ledger bot (agent-fun/btc-ledger/v1): per-asset slow trend following.
#
# The protocol: one closed 15-minute candle per line on stdin, quoted in BTC,
#   {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
# and exactly one decision line back on stdout before the next line is read:
#   {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
# N is a whole number 20..100, a percent of total holdings. Any other answer
# counts as a hold. Read lines until end of input, then exit. Nothing else is
# written to either stream. Standard library only; no network, no files.
#
# How it decides (see STRATEGY.md for the full reasoning and the practice
# numbers): for each asset it tracks the BTC-quoted closes and mirrors the
# ledger from its own decisions and the fills it can infer, so it always knows
# its BTC balance, its positions and its total holdings E without ever being
# told them. It buys 40% of E when the close is above the 32-bar average of
# closes and above the close 8 bars ago, and only once at least 4 bars have
# passed since its last exit of that asset. It sells everything when the close
# falls below the 32-bar average. A drawdown guard sells everything when the
# mirrored equity has fallen more than 2% below its peak. No randomness, no
# look-ahead: only closes already seen and its own past decisions.
#
# What the mirror knows, only as far as each decision needs:
#   - An order decided on an asset's line fills at the open of that asset's
#     next candle, the next step's (t + 15 minutes). So when the asset's next
#     line closes at exactly t + 15 minutes the order filled: a buy leaves it
#     holding, a sell of 100% leaves it holding none. When the next line is
#     later (the asset had no candle at the next step) the order was rejected
#     (no_candle) and nothing changed. An order on the last step never fills.
#   - A buy is only sent when the mirrored BTC balance, less the spend of
#     buys still waiting to fill, covers its spend, so it is never rejected
#     for insufficient_btc. A sell of 100% always sells the whole position.
#   - Prices are compared as Python integers: the strings are exact, no float
#     touches them (the drawdown guard's percent is the only float, and it
#     only crosses a threshold, never a price).
#
# The grader runs `python3 -P -s /bot/main.py` with this directory mounted at
# /bot. One file, no import beyond the standard library.

import json
import sys

STEP_MS = 15 * 60_000
QTY_PER_UNIT = 10 ** 12
START_PBTC = 10 ** 12

MA_WINDOW = 32          # bars in the trend average (8 hours)
DD_GUARD_PCT = 2        # exit everything past this equity drawdown, in percent
ENTRY_PCT = 40          # percent of total holdings per buy
CONFIRM_BARS = 8        # entry also needs the close above the close this far back
COOLDOWN_BARS = 4       # bars to wait after an exit before re-entering an asset
HOLD = {"action": "hold"}


def value(qty, price):
    return (qty * price) // QTY_PER_UNIT


def after_fee(x):
    return (x * 9970) // 10000


class Bot:
    """The strategy plus its mirror of the ledger (balances, positions, fills)."""

    def __init__(self):
        self.btc = START_PBTC
        self.qty = {}          # asset -> inferred units (10^-12)
        self.pending = {}      # asset -> (side, amount, decided_t)
        self.history = {}      # asset -> list of closes (ints)
        self.latest = {}       # asset -> latest close
        self.last_exit_t = {}  # asset -> t of its last sell decision
        self.peak = START_PBTC

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def _settle_pending(self, asset, t, open_):
        """Settle (or reject) the pending order for this asset on its new line."""
        pend = self.pending.get(asset)
        if pend is None:
            return
        side, amount, decided_t = pend
        if t == decided_t + STEP_MS:
            if side == "buy":
                q = (after_fee(amount) * QTY_PER_UNIT) // open_
                if q > 0:
                    self.btc -= amount
                    self.qty[asset] = self.qty.get(asset, 0) + q
            else:
                gross = value(amount, open_)
                self.btc += after_fee(gross)
                self.qty[asset] = self.qty.get(asset, 0) - amount
            del self.pending[asset]
        elif t > decided_t + STEP_MS:
            # The asset had no candle at the next step: rejected (no_candle).
            del self.pending[asset]

    def decide(self, asset, t, open_, close):
        self._settle_pending(asset, t, open_)
        self.history.setdefault(asset, []).append(close)
        self.latest[asset] = close
        hist = self.history[asset]
        e = self.equity()
        if e > self.peak:
            self.peak = e
        dd_pct = (self.peak - e) * 100.0 / self.peak if self.peak > 0 else 0.0
        held = self.qty.get(asset, 0) > 0
        guard_tripped = dd_pct > DD_GUARD_PCT

        def sma():
            return sum(hist[-MA_WINDOW:]) // MA_WINDOW

        # EXIT: the drawdown guard, or the close falling below the average.
        if held:
            if guard_tripped or (len(hist) >= MA_WINDOW and close < sma()):
                return self._sell(asset, t, e)
            return HOLD
        # ENTRY: not holding, close above the average and above the close
        # CONFIRM_BARS back, cooldown since the last exit respected, guard clear.
        if len(hist) >= MA_WINDOW and not guard_tripped:
            confirmed = (len(hist) > CONFIRM_BARS
                         and close > hist[-1 - CONFIRM_BARS])
            cooled = (t - self.last_exit_t.get(asset, -10 ** 18)) >= COOLDOWN_BARS * STEP_MS
            if close > sma() and confirmed and cooled:
                return self._buy(asset, t, e)
        return HOLD

    def _buy(self, asset, t, e):
        # Only send a buy the mirror believes will fill: its spend must fit
        # the BTC balance less the spend of buys still waiting to fill.
        spend = (e * ENTRY_PCT) // 100
        waiting = sum(amt for (s2, amt, _) in self.pending.values() if s2 == "buy")
        if spend > self.btc - waiting or spend <= 0:
            return HOLD
        self.pending[asset] = ("buy", spend, t)
        return {"action": "buy", "pct": ENTRY_PCT}

    def _sell(self, asset, t, e):
        # Sell 100% of total holdings: the quantity is the whole position
        # (E is always at least this position's value, so q >= qty).
        qty = self.qty.get(asset, 0)
        if qty <= 0:
            return HOLD
        q = (e * QTY_PER_UNIT) // self.latest[asset]
        amount = qty if q >= qty else q
        if amount <= 0:
            return HOLD
        self.pending[asset] = ("sell", amount, t)
        self.last_exit_t[asset] = t
        return {"action": "sell", "pct": 100}


def decide_line(line):
    """The decision for one candle line. A line it cannot read (never sent by
    the replay: not JSON, a price that is not a U64 decimal of at most 20
    digits) is answered hold, so it stays in lockstep whatever comes."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    # A U64 has at most 20 digits; a longer string would compare nonsense.
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    # Prices are above 0 in every real candle; a zero would divide by zero
    # in the sell sizing, so answer hold instead of crashing the run.
    if open_ == "0" or close == "0":
        return HOLD
    return BOT.decide(asset, t, int(open_), int(close))


BOT = Bot()


def main():
    """Answer every line on stdin (split on "\\n" alone; an empty one too, with
    a hold) with one decision line on stdout, flushed at once, until end of
    input."""
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide_line(line), separators=(",", ":")) + "\n")
        out.flush()


main()
