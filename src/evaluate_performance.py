"""Step 4: measure returns, risk, and completed trades from Step 3 CSVs."""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PORTFOLIO_FILE = PROJECT_ROOT / "data" / "SPY_portfolio.csv"
TRADES_FILE = PROJECT_ROOT / "data" / "SPY_trades.csv"
DAILY_OUTPUT = PROJECT_ROOT / "data" / "SPY_daily_performance.csv"
TRADES_OUTPUT = PROJECT_ROOT / "data" / "SPY_closed_trades.csv"
METRICS_OUTPUT = PROJECT_ROOT / "data" / "SPY_metrics.csv"
TRADING_DAYS_PER_YEAR = 252


def load_results() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read the saved simulation and reject incomplete or inconsistent inputs."""
    for path in (PORTFOLIO_FILE, TRADES_FILE):
        if not path.is_file():
            raise FileNotFoundError(f"Missing {path}. Run simulate_portfolio.py first.")

    portfolio = pd.read_csv(PORTFOLIO_FILE, parse_dates=["Date"])
    trades = pd.read_csv(TRADES_FILE, parse_dates=["Signal_Date", "Trade_Date"])
    if not {"Date", "Close", "Cash", "Shares", "Equity"}.issubset(portfolio):
        raise ValueError("The portfolio CSV is missing required columns.")
    if not {"Side", "Trade_Date", "Gross_Value", "Fee"}.issubset(trades):
        raise ValueError("The trade CSV is missing required columns.")
    if len(portfolio) < 2 or portfolio["Date"].isna().any():
        raise ValueError("At least two valid portfolio dates are required.")
    if portfolio["Date"].duplicated().any() or not portfolio["Date"].is_monotonic_increasing:
        raise ValueError("Portfolio dates must be unique and chronological.")

    for column in ("Close", "Cash", "Shares", "Equity"):
        values = pd.to_numeric(portfolio[column], errors="raise").to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise ValueError(f"Portfolio {column} contains a nonfinite value.")
    if (portfolio["Equity"] <= 0).any() or (portfolio["Close"] <= 0).any():
        raise ValueError("Equity and closes must be positive.")
    if (portfolio[["Cash", "Shares"]] < 0).any().any():
        raise ValueError("This long-only simulation cannot have negative cash or shares.")
    if not np.allclose(
        portfolio["Equity"], portfolio["Cash"] + portfolio["Shares"] * portfolio["Close"],
        rtol=1e-10, atol=1e-6,
    ):
        raise ValueError("Equity does not match cash plus shares times closing price.")
    return portfolio, trades


def completed_trades(trades: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Pair each executed buy with its later sell; leave a final buy open."""
    closed = []
    entry = None
    for trade in trades.itertuples(index=False):
        if trade.Side == "BUY":
            if entry is not None:
                raise ValueError("A second BUY appeared before the open trade was sold.")
            entry = trade
        elif trade.Side == "SELL":
            if entry is None or trade.Trade_Date <= entry.Trade_Date:
                raise ValueError("A SELL needs an earlier unmatched BUY.")
            amount_spent = entry.Gross_Value + entry.Fee
            amount_received = trade.Gross_Value - trade.Fee
            profit = amount_received - amount_spent
            closed.append({
                "Entry_Date": entry.Trade_Date, "Exit_Date": trade.Trade_Date,
                "Entry_Cost_With_Fee": amount_spent,
                "Exit_Proceeds_After_Fee": amount_received,
                "Net_Profit": profit, "Net_Return_Pct": 100 * profit / amount_spent,
            })
            entry = None
        else:
            raise ValueError(f"Unexpected trade side: {trade.Side}")

    columns = ["Entry_Date", "Exit_Date", "Entry_Cost_With_Fee",
               "Exit_Proceeds_After_Fee", "Net_Profit", "Net_Return_Pct"]
    return pd.DataFrame(closed, columns=columns), entry is not None


def evaluate(portfolio: pd.DataFrame, trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Calculate daily observations and one summary without a benchmark yet."""
    closed, has_open_trade = completed_trades(trades)
    if has_open_trade != (portfolio.iloc[-1]["Shares"] > 0):
        raise ValueError("Final share holdings disagree with the trade ledger.")

    equity = portfolio["Equity"]
    daily_return = equity.pct_change()
    running_peak = equity.cummax()
    drawdown = equity / running_peak - 1.0
    daily = pd.DataFrame({
        "Date": portfolio["Date"], "Equity": equity,
        "Daily_Return": daily_return.fillna(0.0),
        "Running_Peak": running_peak, "Drawdown": drawdown,
    })

    # The first row has no preceding day; omit it from return statistics.
    observed_returns = daily_return.iloc[1:]
    volatility = observed_returns.std(ddof=1)
    sharpe = (np.sqrt(TRADING_DAYS_PER_YEAR) * observed_returns.mean() / volatility
              if volatility > 0 else np.nan)
    years = (portfolio.iloc[-1]["Date"] - portfolio.iloc[0]["Date"]).days / 365.25
    winners = int((closed["Net_Profit"] > 0).sum())
    win_rate = 100 * winners / len(closed) if len(closed) else np.nan
    metrics = pd.DataFrame([{
        "Start_Date": portfolio.iloc[0]["Date"],
        "End_Date": portfolio.iloc[-1]["Date"],
        "Trading_Days": len(portfolio),
        "Initial_Equity": equity.iloc[0], "Final_Equity": equity.iloc[-1],
        "Cumulative_Return_Pct": 100 * (equity.iloc[-1] / equity.iloc[0] - 1),
        "CAGR_Pct": 100 * ((equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1),
        "Sharpe_Zero_Risk_Free": sharpe,
        "Max_Drawdown_Pct": -100 * drawdown.min(),
        "Closed_Trades": len(closed), "Winning_Trades": winners,
        "Win_Rate_Pct": win_rate, "Open_Position": has_open_trade,
        "Exposure_Pct": 100 * (portfolio["Shares"] > 0).mean(),
        "Total_Fees": trades["Fee"].sum(),
    }])
    return daily, closed, metrics


def main() -> None:
    portfolio, trades = load_results()
    daily, closed, metrics = evaluate(portfolio, trades)
    daily.to_csv(DAILY_OUTPUT, index=False, date_format="%Y-%m-%d")
    closed.to_csv(TRADES_OUTPUT, index=False, date_format="%Y-%m-%d")
    metrics.to_csv(METRICS_OUTPUT, index=False, date_format="%Y-%m-%d")
    print(metrics.to_string(index=False))
    print("Saved daily performance, completed trades, and metrics in data/.")
    print("Sharpe assumes 0% risk-free return; the final open trade is excluded from win rate.")


if __name__ == "__main__":
    main()
