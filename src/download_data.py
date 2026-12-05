"""Step 1: obtain and save daily market data for one ticker."""

from pathlib import Path

import yfinance as yf


# The end date is exclusive: 2026-01-01 includes the final day of 2025.
TICKER = "SPY"
START_DATE = "2016-01-01"
END_DATE = "2026-01-01"

# Build the path relative to this file, regardless of the terminal's location.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_FILE = PROJECT_ROOT / "data" / f"{TICKER}_daily.csv"
PRICE_COLUMNS = ["Open", "High", "Low", "Close"]
REQUIRED_COLUMNS = PRICE_COLUMNS + ["Volume"]


def main() -> None:
    """Fetch, check, and save one table of daily OHLCV observations."""
    prices = yf.download(
        TICKER,
        start=START_DATE,
        end=END_DATE,
        interval="1d",
        auto_adjust=True,
        multi_level_index=False,
        progress=False,
    )

    # Fail clearly if Yahoo returned nothing or changed the table shape.
    if prices is None or prices.empty:
        raise ValueError(f"No daily prices returned for {TICKER}.")
    missing_columns = set(REQUIRED_COLUMNS) - set(prices.columns)
    if missing_columns:
        raise ValueError(f"Missing columns: {sorted(missing_columns)}")

    # One row per date; a missing price is not a valid trading observation.
    prices = prices[REQUIRED_COLUMNS].sort_index()
    if prices.index.has_duplicates:
        raise ValueError("Duplicate trading dates found in the download.")
    if prices[PRICE_COLUMNS].isna().any().any():
        raise ValueError("At least one trading day has a missing OHLC price.")
    if (prices[PRICE_COLUMNS] <= 0).any().any():
        raise ValueError("At least one trading day has a nonpositive OHLC price.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    prices.to_csv(OUTPUT_FILE, index_label="Date")
    print(f"Saved {len(prices)} trading days for {TICKER} to {OUTPUT_FILE}")
    print(f"First date: {prices.index.min().date()}")
    print(f"Last date:  {prices.index.max().date()}")
    print(prices.head(3).to_string())


if __name__ == "__main__":
    main()
