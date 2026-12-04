# STRATEGY.md — BTC Ledger trading bot

Entry for make.fun bounty `u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`
("BTC Ledger: Trade 14 Assets, Keep the Most BTC", $50 pool).
Bot: `main.py` (Python 3.13, standard library only).

## How it decides

Relative-momentum trend following on alt/BTC 15-minute closes (ETH, SOL, RAY
quoted in BTC). One decision per candle line; pure integer arithmetic, no
randomness, no network, no wall clock, no files read — two runs on the same
candles answer byte-identically.

**Entry (all conditions must hold, per asset):**

1. The close breaks the 16-bar Donchian high — the highest close of the
   previous 16 candles — by at least **1.00%** (buffer 100 bps). A bare new
   high is not enough; the breakout must clear it by a full percent, so the
   buy does not land in the pullback that usually follows a marginal break.
2. The 16-bar return (close vs. the close 16 bars ago) is at least **+2.00%**
   (200 bps). This is the trend filter: it keeps the bot out of flat,
   choppy stretches where a new high is just noise. On the practice window
   this filter is what turns the flat middle segment from a small loss into
   no trades at all.
3. At most **two assets held at once**, one **40% tranche of total holdings**
   per asset, so after two entries 20% of holdings stays in BTC as reserve.
   A buy is only sent when the BTC balance (less buys already waiting to
   fill) covers the spend — a rejected buy is never issued on purpose.
4. No new entries in the **last 8 steps** of the window (a new position pays
   the 0.3% fee and has no time left to earn it back). After an exit, the
   same asset is on **cooldown for 4 steps** before it may re-enter.

**Exit (whole position, sell 100%):**

- **Trailing stop:** the close falls 2.50% (250 bps) below the highest close
  seen since the position filled. This is the drawdown control: the score
  multiplies final BTC by (1 − worst drawdown), so one deep give-back can
  erase a whole rally. The exit locks the peak instead of letting it bleed.
- **Donchian-low breakdown:** the close undercuts the lowest close of the
  previous 24 candles — the trend that justified the entry is gone.
- Positions still held at the end are closed by the replay's forced sale;
  the bot never manually flattens into the close (that would only pay an
  extra fee for no gain).

**Bookkeeping the bot does itself:** it tracks its BTC balance and each
position's quantity exactly as the replay does — a buy fills at the next
candle's open (quantity = fee-adjusted spend ÷ open), a sell fills the same
way, an order whose asset has no candle at the next step is rejected and
changes nothing. Total holdings E is the BTC balance plus every position at
its latest close, so the 40% tranche is sized against the replay's E.

## Parameters

| Parameter | Value | Meaning |
|---|---|---|
| `DONCH_N` | 16 closes | Entry Donchian window (~4 h) |
| `BUFFER_BPS` | 100 | Breakout must clear the high by ≥1.00% |
| `MIN_TREND_BPS` | 200 | 16-bar return must be ≥+2.00% |
| `TRAIL_BPS` | 250 | Trailing stop 2.50% below peak close |
| `EXIT_M` | 24 closes | Donchian exit window (~6 h) |
| `TRANCHE` | 40 | Buy size, % of total holdings |
| `MAX_POS` | 2 | Max assets held at once |
| `COOLDOWN` | 4 steps | Re-entry wait after an exit |
| `NO_ENTRY_LAST` | 8 steps | No new entries at the end |

No mean-reversion, no shorting (the market is long-only vs. BTC), no
pyramiding (one position per asset at a time), no time stop.

## Measured results (practice window, 2026-12-01 → 12-04, 288 steps)

All figures from `grade-local` runs and from an exact integer replica of the
kit's ledger engine (validated byte-for-byte against the kit's own momentum
baseline: score 620,892,344,722, final 787,967,223,127, drawdown 212,032 ppm,
440 trades, fees 232,407,921,365 pBTC — identical).

| Bot | Score | Final BTC | Worst drawdown | Trades | Fees (BTC) |
|---|---|---|---|---|---|
| **This bot** | **1,030,898,080,437 (1.0309)** | **1.0484** | **1.666%** | **3** | **0.00495** |
| hold baseline | 1,000,000,000,000 (1.0000) | 1.0000 | 0% | 0 (no prize) | 0 |
| momentum baseline | 620,892,344,722 (0.6209) | 0.7880 | 21.203% | 440 | 0.23241 |

The bot beats hold (1.0000) and momentum (0.6209) and its drawdown is an
order of magnitude below momentum's 21.2%. Every trade clears the cost bar
by a wide margin: a 40% tranche round-trip costs ~0.24% of holdings, while
the entries rode a +9–12% leg.

**Walk-forward (three 96-step segments, fresh 1 BTC each):**

| Segment | Window | Score | Trades | Note |
|---|---|---|---|---|
| 1 (steps 0–95) | flat: ETH −0.17%, SOL −0.14%, RAY −1.61% | 1.0000 | 0 | No signal; stayed in BTC |
| 2 (steps 96–191) | choppy: ETH +0.40%, SOL −1.30%, RAY +0.56% | 1.0000 | 0 | Trend filter kept it out |
| 3 (steps 192–287) | rally: ETH +9.66%, SOL +9.41%, RAY +11.72% | 1.0309 | 3 | Caught the rally |

Honest reading: 1 of 3 segments is strictly positive and none is negative —
the first two segments contain no tradable trend, so a trend strategy can at
best stay flat there, and that is what it did. Without the +2.00% trend
filter the middle segment loses ~1.07% (score 0.9893, 2 trades) for only
+0.45% extra on the full window (score 1.0354, 4 trades); the filter was
kept because it trades a small full-window gain for a clean choppy-regime
profile, which is what an unseen final window is most likely to punish.

**Stress tests (full practice window):**

| Test | Score | Final BTC | Drawdown | Trades |
|---|---|---|---|---|
| Base | 1.0309 | 1.0484 | 1.666% | 3 |
| Fee doubled (60 bps/side) | 1.0246 | 1.0433 | 1.786% | 3 |
| Signal delayed 1 extra step | 1.0203 | 1.0378 | 1.686% | 3 |

Both stress tests stay above 1.0.

**Parameter plateau:** each main parameter varied ±20% around the chosen
value (16 of 18 neighbours score > 1.0). Two neighbours dip just under 1.0
and are disclosed: `DONCH_N` = 19 (0.9968) and `MIN_TREND_BPS` = 240
(0.9968) — both are threshold edges where one entry is missed, not a
collapse. `TRANCHE` 32/40/48 gives 1.0247 / 1.0309 / 1.0371; 40 was kept
as the middle of the plateau rather than the largest, because a bigger
tranche also scales the drawdown in a down window (1.98% at 48 vs. 1.67%
at 40).

**Search volume:** about 150 parameter combinations were evaluated in total
across all stages (well over 50, disclosed as required). The search was
staged (Donchian × buffer, then exits, then sizing/filters, then plateau),
not a blind sweep, and the final parameters sit mid-plateau, not on an
isolated peak.

## Known weaknesses (not hidden)

- **One practice window only.** All numbers above are in-sample on a single
  288-step window whose gains are concentrated in its last third. The final
  window (2026-12-11 → 12-14) is a different three days; if it is flat, the
  bot may make **zero trades** and finish at 1.0000 with no prize
  eligibility (at least one filled trade is required). If it trends down,
  the trailing stop bounds the loss to roughly 2–3% of holdings per
  position, but the score would still come in under 1.0.
- **Few trades, concentrated risk.** Only 3 trades on the practice window;
  the edge is "catch a multi-hour alt/BTC rally", nothing else. A rally
  that reverses inside one 15-minute bar can still cost the full trailing
  stop plus the next-open fill slippage.
- **No volume, no high/low in signals.** Volume is always "0" in this data
  and high/low are widened ratio extremes, so the bot uses closes only.
  A breakout that is really a data blip in one pool cannot be told apart
  from a real move until the next close confirms it — the 1.00% buffer is
  the only guard.
- **Next-open fills.** Every signal executes one candle late at the next
  open; in a fast move the fill can be materially worse than the signal
  close. The delay stress test (+1 step) still scores 1.0203, but a gap
  open against the position is not modelled beyond that.
