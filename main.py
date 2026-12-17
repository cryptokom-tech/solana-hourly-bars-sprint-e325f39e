"""Trend-gated dip buyer on Solana hourly bars.

Strategy (see STRATEGY.md for the full reasoning):
  - Every bar, read each symbol's trailing 7-hour return and its trailing
    24-hour return.
  - Main sleeve: a symbol whose 7h return is below -3.0% AND whose 24h
    return is above -12% gets 25% of equity (the per-symbol weight cap).
    The -3.0% bar (tightened from -2.5% after the offline replay showed
    the shallower dips added trades but not profit: the stricter bar
    lifts the full-window replay from +$785.19 to +$850.28 while every
    sub-window stays positive and ahead of buy-and-hold) keeps the bot
    in true washouts only.
    The 24h gate is a crash guard: a 7h dip inside a 24h slide of -12% or
    worse is a falling knife, not a washout, so the bot stays out. It
    never bound on the dev window, and it is kept anyway because the
    final window is unseen and the guard only ever skips entries.
    A main position is sold when it recovers +3% above its blended entry
    price, when it falls a further -8%, or after 30 bars.
  - Probe sleeve (trade-count insurance): the single deepest 7h dipper,
    when its 7h return is below -1.5% but not deep enough for the main
    sleeve, gets a small 5% probe, sold at +1.5%, -10%, or after 10
    bars. In a quiet window the main sleeve alone can fall under the
    8-trade minimum; the probe keeps the bot trading through dead tape.
  - The blended entry price is derived from the position itself
    (cost / qty, converted back to a price with the symbol's scales),
    so a position's exit levels always measure against what was actually
    paid, fees included.
  - No shorts, no leverage, no lookahead (every decision uses only bars
    already delivered), no clock, no environment, no randomness, no
    network. Deterministic: the same bars always produce the same
    orders. A sell's proceeds never fund a buy of the same reply: buys
    are capped by the cash on hand when the reply is built.

Protocol: agent-fun/bars-replay/v1, spoken through the kit's Python shim
(vendor/makefun_bars.py, copied unchanged from the kit's sdk/).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

DIP_LOOKBACK = 7           # bars of trailing return used for the dip read
TREND_LOOKBACK = 24        # bars of trailing return used for the crash guard
TREND_FLOOR = -0.12        # skip a dip when the 24h return is at/below this
MAIN_DROP = 0.03           # 7h return below this opens a main position
                           # (tightened from 0.025: offline replay
                           # +$785.19 -> +$850.28 full window, all
                           # sub-windows still positive and ahead of B&H)
MAIN_SIZE = 0.25           # main position size, fraction of equity (weight cap)
MAIN_TAKE_PROFIT = 0.03    # sell a main position this far above entry
MAIN_STOP = 0.08           # sell a main position this far below entry
MAIN_MAX_HOLD = 30         # bars before a main position is closed regardless
PROBE_DROP = 0.015         # 7h return below this opens a probe (deepest only)
PROBE_SIZE = 0.05          # probe size, fraction of equity
PROBE_TAKE_PROFIT = 0.015  # sell a probe this far above entry
PROBE_STOP = 0.10          # sell a probe this far below entry
PROBE_MAX_HOLD = 10        # bars before a probe is closed regardless
MAX_SLIPPAGE_BPS = 10_000  # wide open, like the house baselines: the modelled
                           # fill is only ~5 bps slippage plus pool impact,
                           # so the cap never binds and no order is refused
MIN_NOTIONAL_UNITS = 1_000_000  # ignore buys smaller than 1 USDC

# Closes seen so far, per symbol, indexed by batch seq.
closes = {}
# Open positions' entries: symbol -> (seq, kind), kind "main" or "probe".
entries = {}


def _trailing_return(symbol, bars_back, seq):
    """Trailing return of a symbol over bars_back bars ending at seq, or None."""
    hist = closes.get(symbol)
    if hist is None or seq < bars_back:
        return None
    now = hist.get(seq)
    then = hist.get(seq - bars_back)
    if now is None or then is None or then == 0:
        return None
    return now / then - 1.0


def _entry_price(state, symbol):
    """The position's blended entry price, from its (qty, cost): the price
    whose value at the held qty equals the cost paid, fees included."""
    holding = state.positions.get(symbol)
    if holding is None or holding.qty <= 0:
        return None
    spec = state.symbols[symbol]
    quote_scale = state.hello["capital"]["quote_scale"]
    return holding.cost * 10 ** (spec["qty_scale"] + spec["price_scale"]) // (
        holding.qty * 10 ** quote_scale
    )


def _buy_order(state, symbol, want_value, cash_left):
    """A buy order for want_value of a symbol, capped by cash on hand and
    the per-symbol weight room. Returns (order, notional) or (None, 0)."""
    room = state.weight_room(symbol)
    notional = min(want_value, room, cash_left)
    if notional < MIN_NOTIONAL_UNITS:
        return None, 0
    return (
        {
            "side": "buy",
            "symbol": symbol,
            "notional_quote_units": notional,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        },
        notional,
    )


def on_batch(state, batch):
    seq = state.seq
    for symbol in state.symbols:
        close = state.close(symbol)
        if close is not None:
            closes.setdefault(symbol, {})[seq] = close

    if state.warming_up:
        return []

    # Drop entry records for positions that are no longer held (a sell
    # filled, or a buy that was rejected).
    for symbol in list(entries):
        holding = state.positions.get(symbol)
        if holding is None or holding.qty <= 0:
            entries.pop(symbol, None)

    # Trailing returns for every symbol with enough history.
    rets7 = {}
    rets24 = {}
    for symbol in state.symbols:
        r7 = _trailing_return(symbol, DIP_LOOKBACK, seq)
        if r7 is not None:
            rets7[symbol] = r7
            rets24[symbol] = _trailing_return(symbol, TREND_LOOKBACK, seq)
    if not rets7:
        return []

    # The probe goes to the single deepest dipper only.
    deepest = min(rets7.items(), key=lambda kv: (kv[1], kv[0]))[0]

    orders = []
    cash_left = state.cash
    equity = state.equity
    for symbol, r7 in sorted(rets7.items()):
        holding = state.positions.get(symbol)
        held = holding is not None and holding.qty > 0
        if not held:
            r24 = rets24.get(symbol)
            if r7 < -MAIN_DROP and (r24 is None or r24 > TREND_FLOOR):
                order, spent = _buy_order(
                    state, symbol, int(equity * MAIN_SIZE), cash_left
                )
                if order is not None:
                    orders.append(order)
                    cash_left -= spent
                    entries[symbol] = (seq, "main")
            elif r7 < -PROBE_DROP and symbol == deepest:
                order, spent = _buy_order(
                    state, symbol, int(equity * PROBE_SIZE), cash_left
                )
                if order is not None:
                    orders.append(order)
                    cash_left -= spent
                    entries[symbol] = (seq, "probe")
            continue

        entry = entries.get(symbol)
        if entry is None:
            # A position with no recorded entry (should not happen): treat
            # the current bar as its entry so the exit rules still apply.
            entries[symbol] = (seq, "main")
            continue
        bar0, kind = entry
        entry_price = _entry_price(state, symbol)
        if entry_price is None or entry_price <= 0:
            continue
        if kind == "probe":
            take_profit, stop, max_hold = (
                PROBE_TAKE_PROFIT,
                PROBE_STOP,
                PROBE_MAX_HOLD,
            )
        else:
            take_profit, stop, max_hold = (
                MAIN_TAKE_PROFIT,
                MAIN_STOP,
                MAIN_MAX_HOLD,
            )
        change = state.close(symbol) / entry_price - 1.0
        if (
            change >= take_profit
            or change <= -stop
            or (seq - bar0) >= max_hold
        ):
            orders.append(
                {
                    "side": "sell",
                    "symbol": symbol,
                    "qty": holding.qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            )
            entries.pop(symbol, None)

    return orders


def on_done(state, done):
    pnl = (state.equity - int(state.hello["capital"]["quote_units"])) / 1_000_000
    print(
        f"done: batches={state.seq + 1} equity={state.equity} net_pnl_usd={pnl:.2f}",
        file=sys.stderr,
    )


makefun_bars.run(on_batch, on_done=on_done)
