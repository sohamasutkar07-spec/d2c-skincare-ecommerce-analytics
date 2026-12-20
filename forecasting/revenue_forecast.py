"""
Forecast the next 3 months of delivered order value (revenue) for the
synthetic D2C skincare dataset.

Revenue definition matches the SQL work: sum of Orders.final_amount for
orders with order_status = 'Delivered', grouped by order month.

Models compared on a 6-month holdout (Jul-Dec 2025):
  1. 3-month moving average (naive baseline)
  2. Seasonal naive (same month last year)
  3. Prophet (yearly seasonality)
The best model on the holdout is refit on all 24 months to forecast Jan-Mar 2026.

Run from the repo root:  python forecasting/revenue_forecast.py
"""
from pathlib import Path
import logging
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from prophet import Prophet

warnings.filterwarnings("ignore")
logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "forecasting" / "outputs"
OUT.mkdir(parents=True, exist_ok=True)
HOLDOUT = 6
HORIZON = 3


def load_monthly_revenue() -> pd.Series:
    orders = pd.read_csv(ROOT / "data" / "Orders.csv")
    orders["order_date"] = pd.to_datetime(orders["order_date"], format="%d-%m-%Y")
    delivered = orders[orders["order_status"] == "Delivered"]
    monthly = (delivered.set_index("order_date")["final_amount"]
               .resample("MS").sum().round(2))
    monthly.name = "revenue"
    return monthly


def moving_average(train: pd.Series, steps: int, window: int = 3) -> np.ndarray:
    return np.repeat(train.iloc[-window:].mean(), steps)


def seasonal_naive(train: pd.Series, steps: int) -> np.ndarray:
    return train.iloc[-12:].iloc[:steps].values if steps <= 12 else None


def prophet_forecast(train: pd.Series, steps: int):
    df = train.reset_index()
    df.columns = ["ds", "y"]
    m = Prophet(yearly_seasonality=True, weekly_seasonality=False,
                daily_seasonality=False, seasonality_mode="additive",
                interval_width=0.80)
    m.fit(df)
    future = m.make_future_dataframe(periods=steps, freq="MS")
    fc = m.predict(future).tail(steps)
    return fc["yhat"].values, fc["yhat_lower"].values, fc["yhat_upper"].values


def scores(actual, pred):
    actual, pred = np.asarray(actual), np.asarray(pred)
    mae = np.mean(np.abs(actual - pred))
    mape = np.mean(np.abs(actual - pred) / actual) * 100
    return round(mae, 2), round(mape, 2)


def main():
    rev = load_monthly_revenue()
    rev.to_csv(OUT / "monthly_delivered_revenue.csv")
    print(f"Months of history: {len(rev)} ({rev.index.min():%b %Y} - {rev.index.max():%b %Y})")
    print(f"Total delivered revenue: {rev.sum():,.2f}\n")

    # ---- 1. Backtest on the last 6 months ----
    train, test = rev.iloc[:-HOLDOUT], rev.iloc[-HOLDOUT:]
    # Seasonal naive for the holdout = Jul-Dec of the previous year
    snaive_test = rev.shift(12).iloc[-HOLDOUT:].values
    preds = {
        "3-month moving average": moving_average(train, HOLDOUT),
        "Seasonal naive (last year)": snaive_test,
        "Prophet": prophet_forecast(train, HOLDOUT)[0],
    }
    rows = []
    for name, p in preds.items():
        mae, mape = scores(test.values, p)
        rows.append({"model": name, "MAE": mae, "MAPE_%": mape})
    bt = pd.DataFrame(rows).sort_values("MAPE_%")
    bt.to_csv(OUT / "backtest_scores.csv", index=False)
    print("Backtest on Jul-Dec 2025 (trained on Jan 2024 - Jun 2025):")
    print(bt.to_string(index=False), "\n")

    # ---- 2. Forecast Jan-Mar 2026 with every model, refit on all data ----
    idx = pd.date_range(rev.index.max() + pd.offsets.MonthBegin(), periods=HORIZON, freq="MS")
    p_mean, p_lo, p_hi = prophet_forecast(rev, HORIZON)
    fc = pd.DataFrame({
        "month": idx.strftime("%Y-%m"),
        "moving_average_3m": moving_average(rev, HORIZON).round(2),
        "seasonal_naive": rev.iloc[-12:-12 + HORIZON].values,
        "prophet": p_mean.round(2),
        "prophet_low_80": p_lo.round(2),
        "prophet_high_80": p_hi.round(2),
    })
    fc.to_csv(OUT / "forecast_next_3_months.csv", index=False)
    print("Forecast, next 3 months:")
    print(fc.to_string(index=False))
    best = bt.iloc[0]["model"]
    col = {"3-month moving average": "moving_average_3m",
           "Seasonal naive (last year)": "seasonal_naive", "Prophet": "prophet"}[best]
    print(f"\nBest model on holdout: {best}. "
          f"Q1 2026 forecast total: {fc[col].sum():,.2f} "
          f"(Q1 2025 actual: {rev['2025-01':'2025-03'].sum():,.2f})")

    # ---- 3. Chart ----
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(rev.index, rev.values, marker="o", color="#1f4e79", label="Actual delivered revenue")
    ax.plot(idx, fc["prophet"], marker="o", ls="--", color="#c0504d", label="Prophet forecast")
    ax.fill_between(idx, fc["prophet_low_80"], fc["prophet_high_80"], color="#c0504d", alpha=0.15,
                    label="Prophet 80% interval")
    ax.plot(idx, fc["moving_average_3m"], marker="s", ls=":", color="#7f7f7f", label="3-month moving average")
    ax.set_title("Monthly delivered revenue and 3-month forecast (synthetic D2C skincare data)")
    ax.set_ylabel("Delivered order value (currency unspecified)")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "revenue_forecast.png", dpi=150)
    print(f"\nSaved outputs to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
