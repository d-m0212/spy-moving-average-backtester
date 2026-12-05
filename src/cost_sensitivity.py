"""Compare the same strategy and benchmark under several fee assumptions."""

from pathlib import Path

import pandas as pd

from compare_benchmark import buy_and_hold
from evaluate_performance import evaluate
from simulate_portfolio import load_inputs, simulate


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "data" / "SPY_cost_sensitivity.csv"
MARKET_FILE = ROOT / "data" / "SPY_daily.csv"
FEE_RATES = (0.0, 0.001, 0.005)  # 0%, 0.1%, 0.5% per executed order.


def main() -> None:
    # Use the same saved prices and crossover labels in every scenario.
    signals = load_inputs()
    daily = pd.read_csv(MARKET_FILE, parse_dates=["Date"])
    if daily["Date"].dt.strftime("%Y-%m-%d").tolist() != signals["Date"].dt.strftime("%Y-%m-%d").tolist():
        raise ValueError("Market and signal dates differ. Regenerate the signal CSV.")

    rows = []
    for fee_rate in FEE_RATES:
        strategy, strategy_orders = simulate(signals, fee_rate=fee_rate)
        benchmark, benchmark_orders = buy_and_hold(daily, fee_rate=fee_rate)
        _, _, strategy_metrics = evaluate(strategy, strategy_orders)
        _, _, benchmark_metrics = evaluate(benchmark, benchmark_orders)
        a, b = strategy_metrics.iloc[0], benchmark_metrics.iloc[0]
        rows.append({
            "Fee_Per_Order_Pct": 100 * fee_rate,
            "Crossover_Final_Equity": a["Final_Equity"],
            "BuyHold_Final_Equity": b["Final_Equity"],
            "Crossover_Return_Pct": a["Cumulative_Return_Pct"],
            "BuyHold_Return_Pct": b["Cumulative_Return_Pct"],
            "Return_Gap_Points": a["Cumulative_Return_Pct"] - b["Cumulative_Return_Pct"],
            "Crossover_Total_Fees": a["Total_Fees"],
            "BuyHold_Total_Fees": b["Total_Fees"],
            "Crossover_Orders": len(strategy_orders),
        })

    result = pd.DataFrame(rows)
    result.to_csv(OUTPUT, index=False)
    print(result.to_string(index=False))
    print(f"Saved {OUTPUT}")


if __name__ == "__main__":
    main()
