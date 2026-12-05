"""Step 5: compare the crossover portfolio with a cost-aware SPY buy-and-hold."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Save a PNG without requiring an interactive window.
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evaluate_performance import evaluate, load_results
from simulate_portfolio import FEE_RATE, INITIAL_CASH


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DAILY_FILE = PROJECT_ROOT / "data" / "SPY_daily.csv"
COMPARISON_FILE = PROJECT_ROOT / "data" / "SPY_comparison.csv"
LATER_FILE = PROJECT_ROOT / "data" / "SPY_later_period.csv"
CURVE_FILE = PROJECT_ROOT / "data" / "SPY_comparison_curve.csv"
CHART_FILE = PROJECT_ROOT / "data" / "SPY_comparison.png"
LATER_START = pd.Timestamp("2021-01-01")


def load_market(strategy: pd.DataFrame) -> pd.DataFrame:
    """Read the same dates and closing prices used by the strategy."""
    if not DAILY_FILE.is_file():
        raise FileNotFoundError(f"Missing {DAILY_FILE}. Run download_data.py first.")
    market = pd.read_csv(DAILY_FILE, parse_dates=["Date"])
    if not {"Date", "Open", "Close"}.issubset(market):
        raise ValueError("Market CSV needs Date, Open, and Close.")
    if len(market) != len(strategy) or not market["Date"].equals(strategy["Date"]):
        raise ValueError("Market and strategy dates differ; rerun the earlier scripts in order.")
    if not np.allclose(market["Close"], strategy["Close"], rtol=1e-10, atol=1e-8):
        raise ValueError("Market closes differ from the strategy's prices.")
    if not np.isfinite(market[["Open", "Close"]].to_numpy(dtype=float)).all():
        raise ValueError("Market prices must be finite.")
    if (market[["Open", "Close"]] <= 0).any().any():
        raise ValueError("Market prices must be positive.")
    return market


def buy_and_hold(market: pd.DataFrame, fee_rate: float = FEE_RATE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Buy at the second day's adjusted open, pay one fee, and never sell."""
    if not 0 <= fee_rate < 1:
        raise ValueError("Fee rate must be between 0 and 1.")
    if len(market) < 2:
        raise ValueError("A benchmark needs at least two trading days.")
    entry = market.iloc[1]
    gross = INITIAL_CASH / (1 + fee_rate)
    fee = gross * fee_rate
    shares = gross / entry["Open"]

    benchmark = market[["Date", "Close"]].copy()
    benchmark["Cash"] = 0.0
    benchmark["Shares"] = shares
    benchmark.loc[0, "Cash"] = INITIAL_CASH
    benchmark.loc[0, "Shares"] = 0.0
    benchmark["Equity"] = benchmark["Cash"] + benchmark["Shares"] * benchmark["Close"]

    entry_order = pd.DataFrame([{
        "Signal_Date": market.iloc[0]["Date"], "Trade_Date": entry["Date"],
        "Side": "BUY", "Adjusted_Open": entry["Open"], "Quantity": shares,
        "Gross_Value": gross, "Fee": fee, "Cash_After": 0.0,
        "Shares_After": shares,
    }])
    return benchmark, entry_order


def later_period(strategy: pd.DataFrame, benchmark: pd.DataFrame) -> pd.DataFrame:
    """Describe 2021 onward relative to each portfolio's first close in that slice."""
    selected = strategy["Date"] >= LATER_START
    a = strategy.loc[selected].reset_index(drop=True)
    b = benchmark.loc[selected].reset_index(drop=True)
    if len(a) < 2 or len(b) != len(a):
        raise ValueError("The requested later period needs at least two matching rows.")

    def summarize(portfolio: pd.DataFrame) -> tuple[float, float]:
        # The first selected close becomes the common 100% reference point.
        normalized = portfolio["Equity"] / portfolio.iloc[0]["Equity"]
        gain = 100 * (normalized.iloc[-1] - 1)
        worst_drop = -100 * (normalized / normalized.cummax() - 1).min()
        return gain, worst_drop

    strategy_gain, strategy_drawdown = summarize(a)
    hold_gain, hold_drawdown = summarize(b)
    return pd.DataFrame([{
        "Start_Close": a.iloc[0]["Date"], "End_Close": a.iloc[-1]["Date"],
        "Strategy_Return_Pct": strategy_gain, "BuyHold_Return_Pct": hold_gain,
        "Strategy_Max_Drawdown_Pct": strategy_drawdown,
        "BuyHold_Max_Drawdown_Pct": hold_drawdown,
    }])


def main() -> None:
    strategy, orders = load_results()
    market = load_market(strategy)
    benchmark, benchmark_order = buy_and_hold(market)
    strategy_daily, _, strategy_metrics = evaluate(strategy, orders)
    benchmark_daily, _, benchmark_metrics = evaluate(benchmark, benchmark_order)

    # Both rows use the same Step 4 formulas and exactly the same date range.
    columns = ["Initial_Equity", "Final_Equity", "Cumulative_Return_Pct",
               "CAGR_Pct", "Sharpe_Zero_Risk_Free", "Max_Drawdown_Pct",
               "Exposure_Pct", "Total_Fees"]
    comparison = pd.concat([
        strategy_metrics[columns].assign(Portfolio="Crossover"),
        benchmark_metrics[columns].assign(Portfolio="Buy_and_Hold"),
    ], ignore_index=True)[["Portfolio", *columns]]
    later = later_period(strategy, benchmark)
    curve = pd.DataFrame({
        "Date": strategy["Date"],
        "Strategy_Equity": strategy["Equity"],
        "BuyHold_Equity": benchmark["Equity"],
        "Strategy_Drawdown": strategy_daily["Drawdown"],
        "BuyHold_Drawdown": benchmark_daily["Drawdown"],
    })

    comparison.to_csv(COMPARISON_FILE, index=False)
    later.to_csv(LATER_FILE, index=False, date_format="%Y-%m-%d")
    curve.to_csv(CURVE_FILE, index=False, date_format="%Y-%m-%d")

    fig, (ax_equity, ax_drawdown) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    ax_equity.plot(curve["Date"], curve["Strategy_Equity"], label="50/200 crossover")
    ax_equity.plot(curve["Date"], curve["BuyHold_Equity"], label="Buy and hold SPY")
    ax_equity.set(ylabel="Portfolio value ($)", title="SPY: equal starting cash, adjusted prices")
    ax_equity.legend()
    ax_drawdown.plot(curve["Date"], 100 * curve["Strategy_Drawdown"], label="50/200 crossover")
    ax_drawdown.plot(curve["Date"], 100 * curve["BuyHold_Drawdown"], label="Buy and hold SPY")
    ax_drawdown.set(xlabel="Date", ylabel="Drawdown (%)")
    for axis in (ax_equity, ax_drawdown):
        axis.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(CHART_FILE, dpi=160)
    plt.close(fig)

    print(comparison.to_string(index=False))
    print("Later period, descriptive only:")
    print(later.to_string(index=False))
    print(f"Saved comparison CSVs and chart: {CHART_FILE}")


if __name__ == "__main__":
    main()
