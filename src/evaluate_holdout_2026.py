"""Step 6: freeze the 50/200 rule and examine previously unused 2026 dates."""

import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yfinance as yf

from compare_benchmark import buy_and_hold
from generate_signals import calculate_signals
from simulate_portfolio import simulate


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "data" / "holdout_2026"
ORIGINAL_SIGNALS = ROOT / "data" / "SPY_signals.csv"
ORIGINAL_PRICES = ROOT / "data" / "SPY_daily.csv"
ANCHOR = pd.Timestamp("2025-12-31")
DOWNLOAD_END_EXCLUSIVE = "2026-12-05"  # Includes the last available session before Dec 5.
TRADING_DAYS_PER_YEAR = 252


def download_snapshot() -> pd.DataFrame:
    """Download one consistent adjusted-price snapshot without changing Step 1 files."""
    fetched = yf.download(
        "SPY", start="2016-01-01", end=DOWNLOAD_END_EXCLUSIVE,
        interval="1d", auto_adjust=True, multi_level_index=False, progress=False,
    )
    if fetched is None or fetched.empty:
        raise ValueError("No SPY prices returned for the holdout download.")
    required = ["Open", "High", "Low", "Close", "Volume"]
    if not set(required).issubset(fetched.columns):
        raise ValueError("The holdout download is missing OHLCV columns.")
    market = fetched[required].sort_index().reset_index()
    if "Date" not in market.columns:
        raise ValueError("The holdout download has no Date column.")
    market["Date"] = pd.to_datetime(market["Date"]).dt.tz_localize(None)
    if market["Date"].duplicated().any():
        raise ValueError("The holdout download has duplicate dates.")
    prices = market[["Open", "High", "Low", "Close"]].to_numpy(dtype=float)
    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError("The holdout download has invalid OHLC prices.")
    if ANCHOR not in set(market["Date"]) or market.iloc[-1]["Date"] <= ANCHOR:
        raise ValueError("Need the 2025-12-31 anchor and at least one 2026 trading day.")
    return market


def audit_historical_changes(signals: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """Compare overlapping dates, and list dates added or lost in the refresh."""
    if not ORIGINAL_SIGNALS.is_file() or not ORIGINAL_PRICES.is_file():
        raise FileNotFoundError("Keep the original Step 1 and Step 2 CSVs for this comparison.")
    old = pd.read_csv(ORIGINAL_SIGNALS, parse_dates=["Date"])
    if not {"Date", "Signal"}.issubset(old) or old["Date"].duplicated().any():
        raise ValueError("Original signals need unique dates and a Signal column.")
    old = old.loc[old["Date"] <= ANCHOR, ["Date", "Signal"]]
    earlier = signals.loc[signals["Date"] <= ANCHOR, ["Date", "Signal"]]
    matched = old.merge(
        earlier, on="Date", how="outer", validate="one_to_one", indicator=True,
        suffixes=("_Original", "_Refreshed"),
    ).sort_values("Date")
    changed = (matched["_merge"] == "both") & (
        matched["Signal_Original"] != matched["Signal_Refreshed"]
    )
    matched["Difference"] = np.select(
        [matched["_merge"] == "left_only", matched["_merge"] == "right_only", changed],
        ["Original_Only", "Refreshed_Only", "Changed_Signal"], default="Same",
    )
    counts = {
        "Pre2026_Signal_Changes": int(changed.sum()),
        "Pre2026_Original_Only_Dates": int((matched["_merge"] == "left_only").sum()),
        "Pre2026_Refreshed_Only_Dates": int((matched["_merge"] == "right_only").sum()),
    }
    differences = matched.loc[matched["Difference"] != "Same", [
        "Date", "Signal_Original", "Signal_Refreshed", "Difference",
    ]]
    return counts, differences


def period_measures(portfolio: pd.DataFrame) -> dict:
    """Measure returns from the 2025-12-31 close, carrying the existing position."""
    period = portfolio.loc[portfolio["Date"] >= ANCHOR].reset_index(drop=True)
    equity = period["Equity"]
    returns = equity.pct_change().iloc[1:]  # 2026 sessions only.
    volatility = returns.std(ddof=1)
    sharpe = (np.sqrt(TRADING_DAYS_PER_YEAR) * returns.mean() / volatility
              if len(returns) > 1 and volatility > 0 else np.nan)
    drawdown = equity / equity.cummax() - 1
    fees = period["Fee"].iloc[1:].sum() if "Fee" in period else 0.0
    return {
        "Anchor_Equity": equity.iloc[0], "Final_Equity": equity.iloc[-1],
        "Return_Pct": 100 * (equity.iloc[-1] / equity.iloc[0] - 1),
        "Sharpe_Zero_Risk_Free": sharpe,
        "Max_Drawdown_Pct": -100 * drawdown.min(),
        "Exposure_Pct": 100 * (period["Shares"].iloc[1:] > 0).mean(),
        "Fees_In_2026": fees,
    }


def sha256(path: Path) -> str:
    """Fingerprint the original input or rule file for the research record."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    market = download_snapshot()
    signals = calculate_signals(market[["Date", "Close"]])
    audit, differences = audit_historical_changes(signals)
    strategy_input = market[["Date", "Open", "Close"]].assign(Signal=signals["Signal"])
    strategy, orders = simulate(strategy_input)
    benchmark, _ = buy_and_hold(market)

    period = market["Date"] >= ANCHOR
    curve = pd.DataFrame({
        "Date": market.loc[period, "Date"].reset_index(drop=True),
        "Strategy_Equity": strategy.loc[period, "Equity"].reset_index(drop=True),
        "BuyHold_Equity": benchmark.loc[period, "Equity"].reset_index(drop=True),
    })
    curve["Strategy_Normalized"] = 100 * curve["Strategy_Equity"] / curve.iloc[0]["Strategy_Equity"]
    curve["BuyHold_Normalized"] = 100 * curve["BuyHold_Equity"] / curve.iloc[0]["BuyHold_Equity"]
    summary = pd.DataFrame([
        {"Portfolio": "Crossover", **period_measures(strategy)},
        {"Portfolio": "Buy_and_Hold", **period_measures(benchmark)},
    ])
    summary.insert(1, "Anchor_Close", ANCHOR)
    summary.insert(2, "Last_Close", market.iloc[-1]["Date"])
    for name, count in audit.items():
        summary[name] = count

    OUTPUT.mkdir(parents=True, exist_ok=True)
    market.to_csv(OUTPUT / "SPY_fresh_market.csv", index=False, date_format="%Y-%m-%d")
    signals.to_csv(OUTPUT / "SPY_fresh_signals.csv", index=False, date_format="%Y-%m-%d")
    differences.to_csv(OUTPUT / "SPY_pre2026_data_audit.csv", index=False, date_format="%Y-%m-%d")
    strategy.to_csv(OUTPUT / "SPY_fresh_portfolio.csv", index=False, date_format="%Y-%m-%d")
    orders.to_csv(OUTPUT / "SPY_fresh_trades.csv", index=False, date_format="%Y-%m-%d")
    curve.to_csv(OUTPUT / "SPY_2026_curve.csv", index=False, date_format="%Y-%m-%d")
    summary.to_csv(OUTPUT / "SPY_2026_summary.csv", index=False, date_format="%Y-%m-%d")

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(curve["Date"], curve["Strategy_Normalized"], label="50/200 crossover")
    ax.plot(curve["Date"], curve["BuyHold_Normalized"], label="Buy and hold SPY")
    ax.axhline(100, color="gray", linewidth=0.8)
    ax.set(title="2026 check: both portfolios start at 100 on 2025-12-31",
           xlabel="Date", ylabel="Value relative to anchor (100 = starting value)")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUTPUT / "SPY_2026_comparison.png", dpi=160)
    plt.close(fig)

    record = {
        "ticker": "SPY", "rule": "50/200 SMA crossover, next-open execution",
        "end_exclusive": DOWNLOAD_END_EXCLUSIVE, "anchor_close": "2025-12-31",
        "last_close": str(market.iloc[-1]["Date"].date()),
        "pre2026_data_audit": audit,
        "sha256": {name: sha256(ROOT / name) for name in (
            "src/generate_signals.py", "src/simulate_portfolio.py",
            "data/SPY_daily.csv", "data/SPY_signals.csv")},
    }
    (OUTPUT / "research_record.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(summary.to_string(index=False))
    print(f"Pre-2026 data audit: {audit}")
    if not differences.empty:
        print("First differences (full list saved to SPY_pre2026_data_audit.csv):")
        print(differences.head(10).to_string(index=False))
    print(f"Saved snapshot, chart, and research record in {OUTPUT}")


if __name__ == "__main__":
    main()
