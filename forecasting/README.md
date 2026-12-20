# Revenue Forecast: Next 3 Months

**Python | pandas | Prophet | matplotlib**

Forecasts monthly delivered revenue for January to March 2026 from the order dates in `data/Orders.csv`.

## Method

- **Revenue** = sum of `final_amount` for `Delivered` orders, by order month (same definition as the SQL KPIs). 24 months of history, Jan 2024 to Dec 2025, total 981,950.65.
- Three models were compared on a **6-month holdout** (trained Jan 2024 to Jun 2025, tested Jul to Dec 2025):

| Model | MAE | MAPE |
|---|---:|---:|
| **3-month moving average** | **13,941** | **30.4%** |
| Seasonal naive (same month last year) | 15,778 | 47.1% |
| Prophet (yearly seasonality) | 18,039 | 51.8% |

The simple moving average won. With only two years of very spiky synthetic data (Aug and Oct 2024 near 75K, Nov 2025 near 21K), Prophet cannot learn a stable yearly pattern and over-fits the spikes.

## Forecast (Jan to Mar 2026)

| Month | 3-month moving avg (chosen) | Prophet | Prophet 80% range |
|---|---:|---:|---:|
| 2026-01 | 39,643 | 35,420 | 24,094 to 45,011 |
| 2026-02 | 39,643 | 23,411 | 13,830 to 33,533 |
| 2026-03 | 39,643 | 30,242 | 20,146 to 40,500 |
| **Q1 total** | **118,929** | 89,074 | |

Q1 2025 actual was 121,039, so the chosen model expects Q1 2026 to be about **1.7% lower** year over year.

![Forecast chart](outputs/revenue_forecast.png)

## Caveats

- A ~30% monthly error means the forecast is a planning range, not a precise target. Quarter totals are more reliable than single months.
- Dataset is synthetic; currency is unspecified.

## Run it

```bash
pip install -r forecasting/requirements.txt
python forecasting/revenue_forecast.py
```

Outputs are written to `forecasting/outputs/`: monthly revenue, backtest scores, the 3-month forecast and the chart.
