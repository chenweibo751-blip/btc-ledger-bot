# btc-ledger-bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/chenweibo751-blip/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/chenweibo751-blip/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for make.fun's **BTC Ledger: Trade 14 Assets, Keep the Most
BTC** bounty. It starts with 1 BTC of paper money and trades ETH, SOL and RAY
against BTC on 15-minute candles, scored on the BTC it finishes with times one
minus its worst drawdown.

## How it decides

Slow per-asset trend following: buy 40% of total holdings when the close is
above the 32-bar average of closes and above the close 8 bars ago; sell
everything when the close falls below the 32-bar average; exit everything
past a 2% equity drawdown from its peak. It mirrors the ledger from its own
decisions and inferred fills, so it always knows its balance and positions
without ever being told them. See [STRATEGY.md](STRATEGY.md) for the full
reasoning — including the honest practice numbers: the strategy did **not**
beat buy-and-hold on the practice window (score 0.958 vs 1.069), and this
entry is a free shot at an unseen final window, not a backtest winner.

## Run it

```sh
python3 -P -s main.py < candles.ndjson
```

One closed 15-minute candle per line on stdin, one decision JSON per line on
stdout. Python 3.13, standard library only — no network, no files, no
randomness.
