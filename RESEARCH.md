# What I found

## The question

I wanted to see whether a basic 50/200-day moving-average crossover on SPY offered a better result than buying and holding SPY. I chose the rule before looking at its results. This is one deliberately simple rule on one asset; I did not search over moving-average windows for the best-looking pair.

## Method

I downloaded daily SPY OHLCV data for 2016-01-04 through 2025-12-31 using `yfinance` with adjusted OHLC prices. A BUY signal appears when the 50-day average moves strictly above the 200-day average after being at or below it the previous trading day. A SELL is the reverse. The averages use each day's close, so an order can only be placed at the **next day's adjusted open**.

The strategy starts with $10,000 cash. It buys with all available cash, allows fractional shares, and sells the full position on a SELL signal. Each executed order pays a 0.1% fee. Cash earns no interest. Open shares are marked to the adjusted close each day. Buy-and-hold starts with the same cash, buys at the second trading day's adjusted open, pays one entry fee, and remains invested. Both positions are still open at the final 2025 close, so neither pays a final exit fee.

The backtest had eight signals but only seven orders. The first SELL, on 2018-12-12, was ignored because the strategy was still in cash. The first BUY was on 2019-03-27. The final BUY on 2025-06-30 was still open on 2025-12-31. Win rate therefore uses three completed BUY-to-SELL trades, not four.

## Full-period results

| Measure | Crossover | Buy-and-hold |
| --- | ---: | ---: |
| Final value | $18,803.59 | $39,909.89 |
| Cumulative return | 88.04% | 299.10% |
| CAGR | 6.52% | 14.86% |
| Annualized Sharpe | 0.53 | 0.86 |
| Maximum drawdown | 33.72% | 33.72% |
| Exposure at daily closes | 54.49% | 99.96% |
| Modeled fees | $87.03 | $9.99 |

Sharpe uses daily close-to-close portfolio returns, their sample standard deviation, 252 trading days per year, and a zero risk-free rate. Maximum drawdown is the largest decline from a previous portfolio-equity peak. The crossover's completed-trade win rate was **66.67% (2 of 3)** after both entry and exit fees. One winning trade did not undo the need to compare total returns and drawdowns.

The crossover lagged buy-and-hold by about **211 percentage points** of cumulative return. It was in cash for a long stretch from 2016 to 2019, missed much of that period's growth, and its 2020 SELL arrived after the largest drawdown had already developed. Its full-period maximum drawdown was **the same** as buy-and-hold's. The results do not support a claim that this rule improved either growth or the worst historical loss in this sample.

## Do fees explain the difference?

I replayed the same signals with three fee assumptions. Only the fee rate changes; prices, signals, and entry dates stay fixed. These values are scenarios, not broker quotes.

| Fee per order | Crossover final value | Buy-and-hold final value |
| ---: | ---: | ---: |
| 0% | $18,935.67 | $39,949.80 |
| 0.1% | $18,803.59 | $39,909.89 |
| 0.5% | $18,284.61 | $39,751.04 |

The crossover underperforms even with zero fees, so fees alone do not explain the gap. They matter more to the crossover because it executes seven orders while the benchmark executes one. The repo includes `src/cost_sensitivity.py` to reproduce this table from the local data files.

## A separate 2026 check

I kept the 50/200 rule and fee assumptions fixed, then downloaded a separate adjusted-price snapshot ending on 2026-12-04. Its pre-2026 trading dates and signal labels matched the original snapshot. Small differences in adjusted price levels changed the replay's 2025-12-31 equity by a few thousandths of a dollar, so I measured later percentage returns from each portfolio's **new** 2025-12-31 closing value.

There were 233 trading sessions in 2026 and no new crossover signals or orders. Both portfolios held SPY throughout. From the 2025-12-31 close through 2026-12-04, both returned **7.60%**, had a **0.59 Sharpe**, and experienced an **11.46% maximum drawdown**. This checks the behaviour of an existing position in a later period. It gives little evidence about the quality of new crossover decisions because none occurred.

## What I would be careful about

- Adjusted OHLC prices are useful for research but are not literal fills. The model assumes we can transact at the adjusted next open, with no additional spread, slippage, or market impact.
- SPY and one 50/200 rule give a narrow result. Other assets or periods may behave differently. Trying many windows and showing only the best would bias the study.
- The 2021–2025 slice was examined after seeing the full-period result. It is descriptive, not an independent holdout. The 2026 slice contains no new trade decisions.
- The data provider can revise history. I kept the original and 2026 snapshots separate and recorded the signal/date audit for the refreshed download.

My conclusion is simple: **the rule worked as code, but it did not beat the straightforward benchmark in this sample.** The valuable part of the project was learning to define execution timing, account for costs, track positions, and judge a result against a fair reference instead of only quoting a positive return.
