# BTC Ledger trading bot (agent-fun/btc-ledger/v1) — entry for make.fun bounty
# "BTC Ledger: Trade 14 Assets, Keep the Most BTC"
# (u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).
#
# Strategy in one paragraph: relative-momentum trend following on alt/BTC
# 15-minute closes. Enter when an asset's close breaks its 16-bar Donchian
# high by at least 1.00% AND its 16-bar return is at least +2.00% (a real
# trend, not a noisy new high). Size is one 40% tranche of total holdings per
# asset, at most two assets held at once, 20% BTC kept in reserve. Exit the
# whole position when the close trails 2.50% below the peak close since entry
# or undercuts its 24-bar Donchian low. No new entries in the last 8 steps.
# See STRATEGY.md for the full reasoning, parameters and test results.
#
# Protocol: read one JSON candle per line on stdin, answer exactly one JSON
# decision per line on stdout, exit at end of input. Python 3.13, standard
# library only. Pure integer arithmetic, no randomness, no network, no wall
# clock, no files read: two runs on the same candles answer byte-identically.

import json
import sys

PBTC = 10 ** 12            # pBTC per BTC; also 10^-12 units per whole unit
START_PBTC = PBTC           # starting balance: 1 BTC
FEE_BPS = 30                # 0.3% per side, as in the rules
BPS = 10_000
STEP_MS = 15 * 60_000       # 15-minute candles
N_STEPS = 288               # steps per window (practice and final alike)

# --- strategy parameters (chosen on the practice window; see STRATEGY.md) ---
DONCH_N = 16               # entry Donchian window, in closes
BUFFER_BPS = 100           # breakout must clear the Donchian high by >= 1.00%
MIN_TREND_BPS = 200        # 16-bar return must be >= +2.00% to enter
TRAIL_BPS = 250            # trailing stop: 2.50% below peak close since entry
EXIT_M = 24                # Donchian exit window, in closes
TRANCHE = 40               # buy size, percent of total holdings
MAX_POS = 2                # at most two assets held at once
COOLDOWN = 4               # steps to wait before re-entering an asset after exit
NO_ENTRY_LAST = 8          # no new entries in the last 8 steps

UNIVERSE = ("ETH", "SOL", "RAY")
HOLD = {"action": "hold"}


def value(qty, price):
    """pBTC that qty (10^-12 units) is worth at price (pBTC per whole unit)."""
    return (qty * price) // PBTC


def after_fee(amount):
    """Amount left after the 0.3% fee."""
    return (amount * (BPS - FEE_BPS)) // BPS


class Bot:
    """One bot's whole state, fed line by line. It tracks its own BTC balance
    and positions exactly the way the replay does, so the total holdings E it
    sizes against are the replay's E: a waiting buy's BTC still counts, a
    waiting sell's position still counts at its latest close."""

    def __init__(self):
        self.t0 = None
        self.closes = {a: [] for a in UNIVERSE}
        self.latest = {}
        self.btc = START_PBTC
        self.qty = {a: 0 for a in UNIVERSE}
        self.pending = {}          # asset -> (side, t, amount); amount is a
        self.entry_open = {}       # spend (buy) or quantity (sell)
        self.peak = {}
        self.held_since = {}
        self.cooldown_until = {}
        for a in UNIVERSE:
            self.entry_open[a] = 0
            self.peak[a] = 0
            self.held_since[a] = -1
            self.cooldown_until[a] = -1

    def equity(self):
        e = self.btc
        for a in UNIVERSE:
            if self.qty[a] > 0:
                e += value(self.qty[a], self.latest[a])
        return e

    def settle_pending(self, asset, t, open_, close):
        """The order decided on this asset's previous line filled at this
        candle's open iff this line is exactly the next step; otherwise the
        replay rejected it (no candle at the next step) and nothing changed."""
        pend = self.pending.pop(asset, None)
        if pend is None:
            return
        side, decided_t, amount = pend
        if t != decided_t + STEP_MS:
            return
        step = (t - self.t0) // STEP_MS
        if side == "buy":
            qty = (after_fee(amount) * PBTC) // open_
            if qty > 0:
                self.btc -= amount
                self.qty[asset] += qty
                self.entry_open[asset] = open_
                self.peak[asset] = close
                self.held_since[asset] = step
        else:
            gross = value(amount, open_)
            self.btc += after_fee(gross)
            self.qty[asset] -= amount
            if self.qty[asset] == 0:
                self.entry_open[asset] = 0
                self.peak[asset] = 0
                self.held_since[asset] = -1
                self.cooldown_until[asset] = step + COOLDOWN

    def decide(self, line):
        """One decision for one candle line. Anything unreadable is a hold,
        so the bot stays in lockstep whatever comes."""
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if not isinstance(asset, str) or asset not in UNIVERSE:
            return HOLD
        if type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        if self.t0 is None:
            self.t0 = t
        o, k = int(open_), int(close)
        step = (t - self.t0) // STEP_MS
        self.settle_pending(asset, t, o, k)
        hist = self.closes[asset]
        hist.append(k)
        self.latest[asset] = k
        # --- held: exit on trailing stop or Donchian-low breakdown ---
        if self.qty[asset] > 0:
            if k > self.peak[asset]:
                self.peak[asset] = k
            trail_hit = k * BPS <= self.peak[asset] * (BPS - TRAIL_BPS)
            donch_hit = False
            if len(hist) > EXIT_M:
                donch_hit = k < min(hist[-EXIT_M - 1:-1])
            if trail_hit or donch_hit:
                self.pending[asset] = ("sell", t, self.qty[asset])
                return {"action": "sell", "pct": 100}
            return HOLD
        # --- flat: entry checks, in the order that fails cheapest first ---
        if asset in self.pending:
            return HOLD
        if step >= N_STEPS - NO_ENTRY_LAST:
            return HOLD
        if len(hist) <= DONCH_N:
            return HOLD
        if step < self.cooldown_until[asset]:
            return HOLD
        held = sum(1 for a in UNIVERSE if self.qty[a] > 0)
        pend_buys = sum(1 for v in self.pending.values() if v[0] == "buy")
        if held + pend_buys >= MAX_POS:
            return HOLD
        level = max(hist[-DONCH_N - 1:-1])
        if k <= level:
            return HOLD
        if k * BPS < level * (BPS + BUFFER_BPS):
            return HOLD
        base = hist[-DONCH_N - 1]
        if (k - base) * BPS < MIN_TREND_BPS * base:
            return HOLD
        spend = self.equity() * TRANCHE // 100
        waiting = sum(v[2] for v in self.pending.values() if v[0] == "buy")
        if spend > self.btc - waiting:
            return HOLD
        self.pending[asset] = ("buy", t, spend)
        return {"action": "buy", "pct": TRANCHE}


def main():
    """Answer every line on stdin with one decision line on stdout, flushed
    at once, until end of input, then exit."""
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
