# Strategy — btc-ledger-bot

Paper-trades ETH, SOL and RAY against BTC on 15-minute candles
(make.fun bounty `u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`).
Starts with 1.0 BTC of paper money. One decision per candle line, filled
at the next candle's open with a 0.3% fee. Score = final BTC × (1 − worst
drawdown), so the bot is built to capture real trends while giving back
as little as possible — not to trade often.

## Signals (per asset, independent)

- **Trend:** fast EMA (8 candles) vs slow EMA (48 candles) on the
  BTC-quoted closes.
- **Entry:** buy when the fast EMA beats the slow EMA by at least 0.5%
  **and** the close is above the close 12 candles ago (positive
  momentum). The 0.5% margin keeps the bot out of flat, choppy
  sideways markets where 15-minute noise dominates and the 0.3% fee
  per trade would bleed the account.
- **Size:** 33% of total holdings per entry, so all three assets can be
  held at once (3 × 33% ≈ the whole account) instead of concentrating
  in whichever asset signals first.
- **Exit:** sell 100% when the fast EMA falls back below the slow EMA
  **and** momentum has turned negative (close below the close 12
  candles ago), or when the close drops 4% below the highest close
  since entry (trailing stop). Requiring momentum confirmation on the
  EMA exit avoids selling on a single noisy candle.
- **Cooldown:** after an exit, the asset is not re-entered for 48 steps
  (12 hours), which stops whipsaw re-buys.
- **No new buys** in the final 4 steps, since an order decided on the
  last step never fills.

## Global equity guard

The bot tracks its own estimated equity (BTC balance + positions at
latest closes, modelling its own fills). If estimated equity falls
2.5% below its peak, new buys are blocked; at a 6% drawdown all
positions are exited. When the bot is flat (no positions, no pending
orders) the peak is re-based to current equity — a realised loss must
not block re-entry forever, since BTC-only equity can never climb back
to an old peak on its own. This bug (a stuck drawdown blocking every
later buy) was found and fixed during practice backtesting.

## Fill modelling

The bot models its own pending orders: a buy/sell decided on one
candle fills at the next candle's open for that asset, and the spend
of pending buys is reserved so the bot never commits more BTC than it
holds (the harness rejects over-committed buys). This keeps its
internal balance/position estimates aligned with the harness.

## Determinism

No randomness, no wall-clock, no network, no floating-point
dependence on timing: the same candle feed always produces the same
decisions. Verified by running the bot twice on the practice feed and
diffing the full decision logs.

## Practice backtest (Dec 1 00:15Z – Dec 4 00:00Z, 288 steps)

Own replay driver implementing the rules' exact integer fill/fee/score
math: final BTC 1.0549, worst drawdown 1.95%, score 1.0344 BTC, 7
filled trades. The practice window was flat for most of its length
with a sharp rally in the final day; the bot sat out the chop and rode
the rally. Practice scores do not count toward the final places.
