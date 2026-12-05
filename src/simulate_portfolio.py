"""Step 3: simulate a cash-and-shares portfolio from saved crossover signals.

Run download_data.py and generate_signals.py first. All prices in this
simulation are adjusted research prices, including the next-day open.
"""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DAILY_FILE = PROJECT_ROOT / "data" / "SPY_daily.csv"
SIGNALS_FILE = PROJECT_ROOT / "data" / "SPY_signals.csv"
PORTFOLIO_FILE = PROJECT_ROOT / "data" / "SPY_portfolio.csv"
TRADES_FILE = PROJECT_ROOT / "data" / "SPY_trades.csv"

INITIAL_CASH = 10_000.0
FEE_RATE = 0.001  # 0.1% of the traded value, on each buy and sell.
TRADE_COLUMNS = [
    "Signal_Date", "Trade_Date", "Side", "Adjusted_Open", "Quantity",
    "Gross_Value", "Fee", "Cash_After", "Shares_After",
]


def load_inputs() -> pd.DataFrame:
    """Require matching dates and closes before combining prices and signals."""
    for path in (DAILY_FILE, SIGNALS_FILE):
        if not path.is_file():
            raise FileNotFoundError(f"Missing {path}. Run the earlier scripts in README order.")

    daily = pd.read_csv(DAILY_FILE, parse_dates=["Date"])
    signals = pd.read_csv(SIGNALS_FILE, parse_dates=["Date"])
    if not {"Date", "Open", "Close"}.issubset(daily.columns):
        raise ValueError("Daily data needs Date, Open, and Close columns.")
    if not {"Date", "Close", "Signal"}.issubset(signals.columns):
        raise ValueError("Signals data needs Date, Close, and Signal columns.")

    # A position must use the same price history that created its signals.
    for name, table in (("daily", daily), ("signals", signals)):
        if table["Date"].isna().any() or table["Date"].duplicated().any():
            raise ValueError(f"{name} dates must be present and unique.")
        if not table["Date"].is_monotonic_increasing:
            raise ValueError(f"{name} dates must be in ascending order.")
    if not daily["Date"].equals(signals["Date"]):
        raise ValueError("Daily and signal dates differ; regenerate the signals CSV.")
    for name, series in (("Open", daily["Open"]), ("daily Close", daily["Close"]),
                         ("signal Close", signals["Close"])):
        values = pd.to_numeric(series, errors="raise").to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values <= 0).any():
            raise ValueError(f"{name} must contain finite, positive prices.")
    if not np.allclose(daily["Close"], signals["Close"], rtol=1e-10, atol=1e-8):
        raise ValueError("Closing prices differ; regenerate the signals CSV.")
    if signals["Signal"].isna().any() or not signals["Signal"].isin(
        ["BUY", "SELL", "HOLD"]
    ).all():
        raise ValueError("Signals must be BUY, SELL, or HOLD on every date.")

    return daily[["Date", "Open", "Close"]].assign(Signal=signals["Signal"])


def simulate(market: pd.DataFrame, fee_rate: float = FEE_RATE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trade at the following open and value holdings at each day's close."""
    if not 0 <= fee_rate < 1:
        raise ValueError("Fee rate must be between 0 and 1.")
    cash = INITIAL_CASH
    shares = 0.0
    portfolio_rows = []
    trade_rows = []

    for i, row in enumerate(market.itertuples(index=False)):
        previous = market.iloc[i - 1] if i > 0 else None
        instruction = previous["Signal"] if previous is not None else "HOLD"
        action = "NONE"
        fee = 0.0

        if instruction == "BUY" and shares == 0.0:
            # Spend all available cash, including the fee; allow fractional shares.
            gross = cash / (1.0 + fee_rate)
            fee = gross * fee_rate
            quantity = gross / row.Open
            shares = quantity
            cash = 0.0
            action = "BUY"
        elif instruction == "SELL" and shares > 0.0:
            # Sell every share and subtract the fee from the sale proceeds.
            quantity = shares
            gross = quantity * row.Open
            fee = gross * fee_rate
            cash = gross - fee
            shares = 0.0
            action = "SELL"

        if action != "NONE":
            trade_rows.append({
                "Signal_Date": previous["Date"], "Trade_Date": row.Date,
                "Side": action, "Adjusted_Open": row.Open,
                "Quantity": quantity, "Gross_Value": gross, "Fee": fee,
                "Cash_After": cash, "Shares_After": shares,
            })

        # Cash does not earn interest. An open position is valued at today's close.
        portfolio_rows.append({
            "Date": row.Date, "Open": row.Open, "Close": row.Close,
            "Signal": row.Signal, "Previous_Signal": instruction,
            "Action": action, "Fee": fee, "Cash": cash, "Shares": shares,
            "Equity": cash + shares * row.Close,
        })

    return pd.DataFrame(portfolio_rows), pd.DataFrame(trade_rows, columns=TRADE_COLUMNS)


def main() -> None:
    market = load_inputs()
    portfolio, trades = simulate(market)
    portfolio.to_csv(PORTFOLIO_FILE, index=False, date_format="%Y-%m-%d")
    trades.to_csv(TRADES_FILE, index=False, date_format="%Y-%m-%d")

    print(f"Saved {len(portfolio)} daily portfolio rows to {PORTFOLIO_FILE}")
    print(f"Saved {len(trades)} executed orders to {TRADES_FILE}")
    print(f"Final equity: ${portfolio.iloc[-1]['Equity']:,.2f}")
    print(f"Open shares at final close: {portfolio.iloc[-1]['Shares']:.6f}")
    print("Performance metrics and benchmark comparison come in later steps.")


if __name__ == "__main__":
    main()
