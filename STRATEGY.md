# Strategy: trend-gated dip buyer

## The problem
The final window is 72 fresh hourly bars (Dec 19–22), scored on net PnL,
and a prize needs a PnL above the house buy-and-hold baseline (equal-weight
all 7 symbols, held). The dev window (Oct 29 – Nov 3, 136 bars) is a
downtrend: buy-and-hold loses −$869 on $10,000 (−8.7%). Every
always-invested design I tested loses money in flat or falling tape —
hourly momentum chasing loses −$400 or worse, and 6-bar rebalancing
whipsaws. The only designs that beat buy-and-hold on this data buy
washouts and sell the bounce: hourly returns mean-revert at this horizon
(7h returns swinging −13% to +8%).

## The design
- **Signal:** trailing 7-hour return per symbol, recomputed every bar,
  plus a trailing 24-hour return as a crash guard.
- **Main sleeve:** a symbol whose 7h return is below −3.0% AND whose 24h
  return is above −12% gets 25% of equity (the per-symbol weight cap).
  The threshold was tightened from −2.5% to −3.0% in a revision: the
  offline replay showed the shallower dips added trades but not profit,
  and the stricter bar lifts the full-window score from +$785.19 to
  +$850.28 while every sub-window stays positive and ahead of
  buy-and-hold (the quiet sub-window thins to +$22.11, still beating
  buy-and-hold's −$17.61 there).
  The 24h gate skips dips inside a genuine slide: a 7h dip inside a 24h
  fall of −12% or worse is a falling knife, not a washout. The gate never
  bound on the dev window, and it is kept anyway — the final window is
  unseen, and the guard only ever skips entries, so it can only save the
  entry from a crash continuation.
- **Exits:** a main position is sold at +3% above its blended entry
  price, at −8% (stop), or after 30 bars, whichever comes first. The
  blended entry price is derived from the position itself (cost / qty),
  so exits always measure against what was actually paid, fees included.
- **Probe sleeve (trade-count insurance):** the single deepest 7h dipper,
  when its 7h return is below −1.5% but not deep enough for the main
  sleeve, gets a small 5% probe, sold at +1.5%, −10%, or after 10 bars.
  In a quiet window the main sleeve alone can fall under the 8-trade
  minimum; the probe keeps the bot trading through dead tape.
- **Execution:** sells fill at the next open; buys in the same reply are
  capped by the cash on hand, since a sell's proceeds never fund a buy
  of the same reply. Slippage cap is wide open (10,000 bps), like the
  house baselines — the modelled fill is ~5 bps plus pool impact, so
  the cap never binds and no order is refused.

## Measured on the dev window (offline replay, same fill model)
Full 136-bar window: **+$850.28, 48 trades, max drawdown 3.9%**
(vs buy-and-hold −$869.34). At 2x fees the full-window score stays
+$773.27. On three fresh 72-bar sub-windows (the final window's shape):
+$712.73 / +$22.11 / +$129.89, each beating buy-and-hold (−$686.14 /
−$17.61 / −$311.77) with 26 / 14 / 22 trades, so the 8-trade minimum
bar is met with margin in every window, and every sub-window is
positive. Worst sub-window margin over buy-and-hold: +$39.72.

## What did not work (tested and rejected)
- Hourly momentum rotation (top-1/2/3 by 1–6h return, rebalanced every
  1–3 bars): −$400 to −$1,900. Momentum does not persist at this horizon.
- 12h conviction-scaled rotation: +$214 on this window, but only ~32
  trades and a thinner quiet-window margin.
- SMA mean-reversion (buy below the 12h/24h moving average, sell at the
  average): −$55 to +$454, and 0 trades in the quiet sub-window — it
  fails the 8-trade minimum where it matters.
- Volatility-scaled dips (buy at −1.5σ of trailing 24h hourly stdev):
  −$300 to +$169, deeply negative in the quiet sub-windows.
- Staggered dip ladder (12% at −2%, +13% at −5%, TP +2%, hold 30):
  best worst-window margin (+$92) but only +$381 full-window and a
  negative quiet-window score in some variants — it grinds where the
  gated dip buyer earns.
- Shallower main threshold (−2.5%): the original setting; the offline
  replay showed the extra trades it fires add no profit, and the
  full-window score is lower (+$785.19 vs +$850.28 at −3.0%).
- Take-profit above +3% or hold beyond 30 bars: no gain on this window
  (exits are dominated by the hold cap and the stop, not the TP level).

## What it does not do
No shorts, no leverage, no lookahead (every decision uses only bars
already delivered), no clock, no environment, no randomness, no network.
Deterministic: the same bars always produce the same orders.
