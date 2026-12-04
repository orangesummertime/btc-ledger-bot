#!/usr/bin/env python3
"""BTC Ledger bot — paper-trades ETH, SOL and RAY against BTC on
15-minute candles (make.fun bounty
u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).

Protocol: one JSON candle line per asset on stdin, exactly one JSON
decision line on stdout per line, exit at EOF. No network, no
randomness, no wall-clock use — fully deterministic.

Strategy (see STRATEGY.md): per-asset EMA trend following with a
momentum filter and an entry-strength margin, 33% buys so all three
assets can be held at once, exits on confirmed trend reversal or a 4%
trailing stop, plus a global equity-peak guard that blocks new buys
after a 2.5% drawdown and exits everything after a 6% drawdown.
"""

import json
import sys

# --- tunables (tuned on the practice window only; see STRATEGY.md) ---
FAST_N = 8        # fast EMA span (candles)
SLOW_N = 48       # slow EMA span (candles)
MOM_N = 12        # momentum lookback (candles)
ENTRY_MARGIN = 0.005  # require fast EMA to beat slow EMA by this fraction
BUY_PCT = 33      # percent of total holdings per entry
TRAIL_PCT = 0.04  # trailing stop below peak close since entry
EXIT_MOM = True   # EMA exit also needs negative momentum (avoids noise exits)
GUARD_BUY_DD = 0.025   # block new buys beyond this equity drawdown
GUARD_EXIT_DD = 0.06   # exit all positions beyond this equity drawdown
COOLDOWN = 48     # steps to wait after an exit before re-entering
LAST_BUY_STEP = 284  # no new buys in the final steps (orders would not fill)

ASSETS = ("ETH", "SOL", "RAY")
START_BTC = 1.0   # paper BTC, in BTC units (floats are only estimates here)


class AssetState:
    __slots__ = ("closes", "ema_fast", "ema_slow", "in_pos", "pending",
                 "entry", "peak", "cooldown", "qty", "pend_qty")

    def __init__(self):
        self.closes = []      # close prices (float pBTC per unit)
        self.ema_fast = None
        self.ema_slow = None
        self.in_pos = False   # position believed held (filled)
        self.pending = None   # ("buy"/"sell", pct) decided last line, fills at next open
        self.entry = 0.0      # fill price of current position
        self.peak = 0.0       # highest close since entry
        self.cooldown = 0     # steps remaining before re-entry allowed
        self.qty = 0.0        # units held (float estimate)
        self.pend_qty = 0.0   # qty of pending sell, for equity estimate


def ema_update(prev, price, n):
    k = 2.0 / (n + 1)
    return price if prev is None else prev + k * (price - prev)


def main():
    states = {a: AssetState() for a in ASSETS}
    balance = START_BTC      # float BTC estimate
    reserved = 0.0           # BTC committed to pending buys not yet filled
    equity_peak = START_BTC
    exit_all = False
    step = -1
    last_t = None

    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            asset = msg["asset"]
            close = float(msg["close"])
            open_px = float(msg["open"])
        except Exception:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        if asset not in states:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue

        st = states[asset]
        if last_t is None or msg.get("t") != last_t:
            step += 1
            last_t = msg.get("t")
            for s in states.values():
                if s.cooldown > 0:
                    s.cooldown -= 1

        # --- settle fills from the previous line's decision -----------
        # A buy/sell decided on the previous candle for this asset fills
        # at this candle's open.
        if st.pending is not None:
            action, pct, est_e = st.pending
            st.pending = None
            if action == "buy":
                spend = est_e * pct / 100.0
                reserved -= spend
                if spend <= balance:
                    qty = spend * 0.997 / open_px
                    if qty > 0:
                        balance -= spend
                        st.qty += qty
                        st.in_pos = True
                        st.entry = open_px
                        st.peak = open_px
            else:  # sell: amount sized off the decision-time equity,
                # filled at this candle's open
                qty = min(st.qty, est_e * pct / 100.0 / open_px if open_px > 0 else st.qty)
                if qty > 0:
                    balance += qty * open_px * 0.997
                    st.qty -= qty
                    if st.qty <= 1e-18:
                        st.qty = 0.0
                        st.in_pos = False
                        st.cooldown = COOLDOWN

        # --- update indicators ----------------------------------------
        st.closes.append(close)
        st.ema_fast = ema_update(st.ema_fast, close, FAST_N)
        st.ema_slow = ema_update(st.ema_slow, close, SLOW_N)
        if st.in_pos and close > st.peak:
            st.peak = close

        # --- estimated total holdings (for the equity guard) ----------
        est_equity = balance + sum(
            s.qty * (s.closes[-1] if s.closes else 0.0) for s in states.values()
        )
        flat = not any(s.in_pos or s.pending is not None for s in states.values())
        if flat:
            # When flat, the drawdown is realised; re-base the peak so a
            # past loss cannot block re-entry forever (BTC-only equity
            # can never climb back to an old peak on its own).
            equity_peak = est_equity
        if est_equity > equity_peak:
            equity_peak = est_equity
        drawdown = 1.0 - est_equity / equity_peak if equity_peak > 0 else 0.0
        if drawdown >= GUARD_EXIT_DD:
            exit_all = True
        elif drawdown < GUARD_BUY_DD:
            exit_all = False

        # --- decide ----------------------------------------------------
        action = "hold"
        pct = 0
        warm = len(st.closes) > SLOW_N
        if warm:
            trend_up = st.ema_fast > st.ema_slow * (1.0 + ENTRY_MARGIN)
            momentum = close > st.closes[-MOM_N - 1] if len(st.closes) > MOM_N else False
            if st.in_pos:
                trend_down = st.ema_fast < st.ema_slow
                if EXIT_MOM and trend_down:
                    trend_down = close < st.closes[-MOM_N - 1]
                trail_hit = st.peak > 0 and close < st.peak * (1.0 - TRAIL_PCT)
                if exit_all or trend_down or trail_hit:
                    action, pct = "sell", 100
            else:
                spend = est_equity * BUY_PCT / 100.0
                if (trend_up and momentum and st.cooldown == 0
                        and not exit_all and drawdown < GUARD_BUY_DD
                        and step < LAST_BUY_STEP and st.pending is None
                        and spend <= balance - reserved):
                    reserved += spend
                    action, pct = "buy", BUY_PCT

        if action == "buy":
            st.pending = ("buy", pct, est_equity)
            out.write('{"action":"buy","pct":%d}\n' % pct)
        elif action == "sell":
            st.pending = ("sell", pct, est_equity)
            out.write('{"action":"sell","pct":%d}\n' % pct)
        else:
            out.write('{"action":"hold"}\n')
        out.flush()


if __name__ == "__main__":
    main()
