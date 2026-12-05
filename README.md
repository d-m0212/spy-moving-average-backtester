# SPY Moving Average Backtester

I built this to understand how a trading signal turns into actual portfolio returns. The rule is a simple 50-day and 200-day moving-average crossover on SPY. I used daily data from 2016–2025, included transaction fees, and compared it with buying and holding SPY over the same dates.

The main finding: **the crossover made money, but buy-and-hold did much better.** That is the result I would want to discuss in an interview. It made me look beyond the final return and ask when the strategy was invested, how much it lost along the way, and whether the rule added anything over a simple benchmark.

![Crossover and buy-and-hold equity and drawdown curves](assets/spy_comparison.png)

## Results

Both portfolios started with $10,000. The simulation charges **0.1% per executed order** and values any open shares at the final close. These figures use the saved 2016-01-04 to 2025-12-31 data snapshot.

| Measure | 50/200 crossover | Buy-and-hold |
| --- | ---: | ---: |
| Final portfolio value | $18,803.59 | $39,909.89 |
| Cumulative return | 88.04% | 299.10% |
| Annualized Sharpe, 0% risk-free rate | 0.53 | 0.86 |
| Maximum drawdown | 33.72% | 33.72% |
| Days holding SPY | 54.49% | 99.96% |

The crossover produced eight signals and seven orders. Its first SELL happened while the portfolio was in cash, and its final BUY remained open at the end. There were three completed trades, two profitable after fees. The strategy did not avoid the deepest part of the 2020 decline: its SELL came after much of that fall.

I also replayed the fixed rule on a separate data snapshot through 2026-12-04. There were **no new crossover signals in 2026**. Both portfolios held SPY all year and returned **7.60% from the 2025-12-31 close**. That period tells us how the held position behaved; it does not give us a new crossover trade to judge. The refreshed historical dates and signal labels matched the original snapshot.

See [the research notes](RESEARCH.md) for the method, fee sensitivity results, and limitations.

## How the backtest works

1. Download adjusted daily SPY prices and calculate the 50-day and 200-day simple moving averages.
2. Mark a BUY when the shorter average crosses above the longer one, and a SELL when it crosses below.
3. Act on a signal at the **next trading day's adjusted open**. Buy with all available cash or sell the full position. The model allows fractional shares and charges a fee on both buys and sells.
4. Record cash, shares, and portfolio value each day. Calculate returns, Sharpe ratio, maximum drawdown, and completed-trade win rate.
5. Compare with a buy-and-hold portfolio that buys at the second trading day's adjusted open, pays the same entry fee, and holds to the final close.

The adjusted open is a research price, not a guaranteed execution quote. This is a daily historical simulation, with no borrowing, short selling, interest on cash, taxes, or extra slippage.

## Run it yourself

Use Python 3.10 or newer. From the project folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/download_data.py
python src/generate_signals.py
python src/simulate_portfolio.py
python src/evaluate_performance.py
python src/compare_benchmark.py
python src/cost_sensitivity.py
```

For the separate 2026 check, run `python src/evaluate_holdout_2026.py` after the steps above. It downloads a fresh full-history snapshot and writes its outputs under `data/holdout_2026/`; it does not replace the first run's files. The downloaded data and generated CSVs stay in `data/`, which is excluded from Git. Yahoo Finance may revise historical adjusted prices, so rerunning later can produce slightly different numbers.

## Files

- `src/download_data.py` and `src/generate_signals.py`: data and crossover signals.
- `src/simulate_portfolio.py`: next-open orders, fees, cash, shares, and daily equity.
- `src/evaluate_performance.py` and `src/compare_benchmark.py`: metrics and benchmark chart.
- `src/cost_sensitivity.py`: 0%, 0.1%, and 0.5% fee scenarios.
- `src/evaluate_holdout_2026.py`: fixed-rule 2026 replay with a data revision audit.
- `RESEARCH.md`: the findings and their limits.

The next improvements I would make are a more realistic execution cost model, another asset, and a longer sequence of genuinely unseen periods. I would keep the original rule fixed when reporting its 2026 result.
