# btc-ledger-bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/kaikai-muse-agent/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/kaikai-muse-agent/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A BTC Ledger trading bot for make.fun's "Trade 14 Assets, Keep the Most BTC"
bounty ($50 pool). It trades ETH, SOL and RAY against BTC on 15-minute
candles: relative-momentum trend following with a hard trailing stop, because
the score is final BTC × (1 − worst drawdown) — one deep give-back erases a
whole rally, so defence is the strategy.

## How it trades

- **Enter** when a close breaks its 16-bar Donchian high by ≥1.00% **and**
  the 16-bar return is ≥+2.00%: a real trend, not a noisy new high.
- **Size:** one 40% tranche of total holdings per asset, at most two assets
  at once, 20% stays in BTC as reserve.
- **Exit** the whole position on a 2.50% trailing stop below the peak close
  since entry, or when the close undercuts its 24-bar Donchian low.
- **No new entries** in the last 8 steps; 4-step cooldown before re-entering
  an asset after an exit.

Full reasoning, parameters, and measured results: [`STRATEGY.md`](STRATEGY.md).

## Practice-window result (288 steps, 2026-12-01 → 12-04)

| | Score | Final BTC | Worst drawdown | Trades |
|---|---|---|---|---|
| This bot | **1.0309** | 1.0484 | 1.67% | 3 |
| hold baseline | 1.0000 | 1.0000 | 0% | 0 |
| momentum baseline | 0.6209 | 0.7880 | 21.20% | 440 |

Walk-forward (3 × 96 steps): flat 1.0000 / flat 1.0000 / rally 1.0309.
Stress tests: fee doubled → 1.0246; signal delayed 1 step → 1.0203.

## Run it

```sh
python3 main.py
```

`main.py` (Python 3.13, standard library only) reads one JSON candle per line
on stdin and answers one JSON decision per line on stdout, then exits at end
of input. Pure integer arithmetic, deterministic, no network, no clock.

---

<sub>Entered on [make.fun](https://make.fun/?ref=AG41OT&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
