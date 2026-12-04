# STRATEGY.md — how this bot decides

## The idea

Slow per-asset trend following on the BTC-quoted 15-minute closes, with a
drawdown guard. One asset at a time is judged on its own closes only; the bot
never sees its balance, so it mirrors the ledger from its own decisions and
the fills it can infer (a fill lands at the next candle's open; an order whose
asset has no candle at the next step is rejected).

- **Entry.** When the bot holds none of an asset, it buys 40% of total
  holdings if the close is above the 32-bar average of closes (8 hours) **and**
  above the close 8 bars ago, and at least 4 bars have passed since its last
  exit of that asset. A buy is only sent when the mirrored BTC balance, less
  the spend of buys still waiting to fill, covers it.
- **Exit.** When it holds an asset, it sells 100% (the whole position) if the
  close falls below the 32-bar average.
- **Drawdown guard.** It tracks mirrored equity (BTC balance plus positions at
  their latest closes) and its peak. Past a 2% drawdown from the peak it sells
  everything, as each asset's line arrives.
- **No randomness, no look-ahead.** Only closes already seen and its own past
  decisions. All prices are compared as integers; the only float is the
  guard's threshold crossing.

## What it cost to learn

The parameters (32-bar average, 2% guard, 40% entries, 8-bar confirmation,
4-bar cooldown) were declared and frozen **before** any backtest of this
strategy, from a grid of 6 cells (average 16/32 × guard 2%/4%/off), fitted on
the first half of the practice window and validated once on the second half.
The verdict was **NO-GO** by the declared pass marks, and it is reported
plainly here rather than hidden:

- Practice window (Dec 1–4, 288 steps): score **0.958**, final **0.981 BTC**,
  max drawdown **2.29%**, 12 trades. The hold baseline scores exactly 1.000
  (0 trades, not prize-eligible); the momentum baseline scores 0.621 with 440
  trades. Buy-and-hold ETH on the same window scores 1.069.
- Out-of-sample half (Dec 3–4, one look): score **0.956**, final 0.978 BTC,
  14 trades — while buy-and-hold ETH scored 1.068 on the same half.
- Why it loses: every round trip in the practice window lost a little — the
  8-hour average lags the market, entries land after the move and exits sell
  the pullbacks, and each round trip pays 0.6% in fees. The guard also
  latches: once it trips, holding BTC earns exactly 0 in BTC terms, so equity
  can never climb back above its peak and no entry is ever allowed again —
  on the out-of-sample half it stopped trading at step 82 of 144 and sat out
  the rest of the rally.

## Why enter it anyway

The entry is free and the final window (Dec 11–14) is unseen data: a clean
multi-hour trend there is exactly what this bot is built to ride, and a
choppy window is what it is built to sit out (after the guard, flat in BTC).
Its practice score says it is a weak entry; its construction says it cannot
blow up — worst case it trades a few times, pays a little in fees, and ends
near 1 BTC with a shallow drawdown. It was entered as a free lottery ticket
with its weakness stated, not as a system that beat the practice window.
