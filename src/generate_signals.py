"""Step 2: calculate SPY's 50/200-day moving-average crossover signals.

Run download_data.py first. This script reads its saved CSV; it does not
download data or simulate trades.
"""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_FILE = PROJECT_ROOT / "data" / "SPY_daily.csv"
OUTPUT_FILE = PROJECT_ROOT / "data" / "SPY_signals.csv"
FAST_WINDOW = 50
SLOW_WINDOW = 200


def load_prices(path: Path) -> pd.DataFrame:
    """Read chronological, unique dates and valid adjusted closing prices."""
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Run python src/download_data.py first.")

    prices = pd.read_csv(path)
    missing = {"Date", "Close"} - set(prices.columns)
    if missing:
        raise ValueError(f"Missing CSV columns: {sorted(missing)}")

    prices["Date"] = pd.to_datetime(prices["Date"], errors="raise")
    prices["Close"] = pd.to_numeric(prices["Close"], errors="raise")
    if prices["Date"].isna().any() or prices["Date"].duplicated().any():
        raise ValueError("Dates must be present and unique.")
    if not np.isfinite(prices["Close"].to_numpy()).all() or (prices["Close"] <= 0).any():
        raise ValueError("Closing prices must be finite and positive.")

    prices = prices[["Date", "Close"]].sort_values("Date").reset_index(drop=True)
    if len(prices) <= SLOW_WINDOW:
        raise ValueError(f"Need at least {SLOW_WINDOW + 1} daily prices to detect a crossover.")
    return prices


def calculate_signals(prices: pd.DataFrame) -> pd.DataFrame:
    """Mark a cross only when both today's and yesterday's averages exist."""
    result = prices.copy()
    result["SMA_50"] = result["Close"].rolling(FAST_WINDOW, min_periods=FAST_WINDOW).mean()
    result["SMA_200"] = result["Close"].rolling(SLOW_WINDOW, min_periods=SLOW_WINDOW).mean()

    fast = result["SMA_50"]
    slow = result["SMA_200"]
    previous_fast = fast.shift(1)
    previous_slow = slow.shift(1)
    comparable = previous_fast.notna() & previous_slow.notna()

    buy = comparable & (fast > slow) & (previous_fast <= previous_slow)
    sell = comparable & (fast < slow) & (previous_fast >= previous_slow)
    result["Signal"] = "HOLD"
    result.loc[buy, "Signal"] = "BUY"
    result.loc[sell, "Signal"] = "SELL"
    return result


def main() -> None:
    prices = load_prices(INPUT_FILE)
    signals = calculate_signals(prices)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    signals.to_csv(OUTPUT_FILE, index=False, date_format="%Y-%m-%d")

    print(f"Saved {len(signals)} rows to {OUTPUT_FILE}")
    print(f"BUY signals: {(signals['Signal'] == 'BUY').sum()}")
    print(f"SELL signals: {(signals['Signal'] == 'SELL').sum()}")
    print(signals.loc[signals["Signal"] != "HOLD"].head(10).to_string(index=False))
    print("Signals use each day's close and become known only after that close.")


if __name__ == "__main__":
    main()
