# btc-ledger-bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/orangesummertime/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/orangesummertime/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A deterministic Python paper-trading bot for the make.fun
[BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
bounty: it trades ETH, SOL and RAY against BTC on 15-minute candles,
starting with 1.0 BTC of paper money, and is scored on final BTC ×
(1 − worst drawdown).

Strategy: per-asset EMA trend following (8 vs 48 candles) with a
momentum filter and a 0.5% entry-strength margin, 33% buys so all three
assets can be held at once, exits on confirmed trend reversal or a 4%
trailing stop, a 48-step re-entry cooldown, and a global equity-peak
guard. See [STRATEGY.md](STRATEGY.md) for the full description.
Practice backtest (Dec 1–4, 2026): final BTC 1.0549, worst drawdown
1.95%, score 1.0344 BTC. Nothing trades for real.

## Run it

```sh
python3 main.py < candles.ndjson
```

The bot reads one JSON candle line per asset from stdin and answers
each with exactly one JSON decision line on stdout
(`{"action":"hold"}`, `{"action":"buy","pct":33}` or
`{"action":"sell","pct":100}`), then exits at EOF. No network, no
randomness — the same feed always gives the same decisions.

Entered on [make.fun](https://make.fun/?ref=j6ctznzy)
