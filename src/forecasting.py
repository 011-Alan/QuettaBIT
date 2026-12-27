"""Bonus B: Four-week Night Demand Forecast (Weeks 17–20) with baseline comparison."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def _compute_error_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mape = float(np.mean(np.abs(err) / np.maximum(y_true, 1.0)) * 100.0)
    return {"MAE": mae, "RMSE": rmse, "MAPE_pct": mape}


def build_night_demand_forecast(
    delivered: pd.DataFrame,
    cities: Optional[List[str]] = None,
    horizon_weeks: int = 4,
) -> Dict[str, Any]:
    """Forecast the next 4 weeks (28 days: Weeks 17–20) of Night Owl order demand.

    Compares 4 models using a 2-week (14-day: Weeks 15–16) holdout backtest on daily night orders:
      1. Naive Baseline (4-week rolling mean)
      2. Damped Holt Exponential Smoothing (additive damped trend)
      3. Ridge Regression (day-of-week + log-decayed time feature to model post-launch novelty stabilization)
      4. Simple Exponential Smoothing (SES, level-only)
    """
    from sklearn.linear_model import Ridge
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    df = delivered[delivered["since_launch"] & delivered["is_night"]]
    if cities:
        df = df[df["city"].isin(cities)]

    # Build complete 56-day daily series (2026-09-28 to 2026-11-22)
    all_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D")
    daily = (
        df.groupby("order_date")
        .size()
        .reindex(all_dates, fill_value=0)
        .rename("orders")
        .reset_index()
        .rename(columns={"index": "order_date"})
    )
    daily["day_idx"] = np.arange(len(daily))
    daily["dow"] = daily["order_date"].dt.dayofweek
    daily["week_num"] = (daily["day_idx"] // 7) + 9

    y = daily["orders"].to_numpy(dtype=float)
    n_days = len(y)
    holdout_days = 14
    train_y = y[:-holdout_days]
    test_y = y[-holdout_days:]

    def _make_ridge_features(day_indices: np.ndarray, dows: np.ndarray) -> np.ndarray:
        # Decay curve 1/(1 + t/14) captures post-launch novelty settling into steady state
        inv_t = 1.0 / (1.0 + day_indices / 14.0)
        dow_ohe = np.eye(7)[dows]
        return np.column_stack([inv_t, dow_ohe])

    # 1. Naive baseline: mean of last 28 days of training
    pred_naive_bt = np.full(holdout_days, float(np.mean(train_y[-28:])))

    # 2. Simple Exponential Smoothing (level-only)
    ses_bt = ExponentialSmoothing(train_y, trend=None, seasonal=None).fit(optimized=True)
    pred_ses_bt = np.asarray(ses_bt.forecast(holdout_days), dtype=float)

    # 3. Damped Holt Exponential Smoothing
    holt_bt = ExponentialSmoothing(
        train_y, trend="add", damped_trend=True, seasonal=None
    ).fit(optimized=True)
    pred_holt_bt = np.asarray(holt_bt.forecast(holdout_days), dtype=float)

    # 4. Ridge Regression (novelty decay + day-of-week)
    X_train = _make_ridge_features(
        daily["day_idx"].to_numpy()[:-holdout_days],
        daily["dow"].to_numpy()[:-holdout_days],
    )
    X_test = _make_ridge_features(
        daily["day_idx"].to_numpy()[-holdout_days:],
        daily["dow"].to_numpy()[-holdout_days:],
    )
    ridge_bt = Ridge(alpha=5.0).fit(X_train, train_y)
    pred_ridge_bt = ridge_bt.predict(X_test)

    # Weekly-aggregated backtest errors (2 holdout weeks: W15, W16)
    actual_wk_bt = np.array([test_y[:7].sum(), test_y[7:].sum()])

    model_preds_bt = {
        "Naive 4-Week Rolling Mean (Baseline)": pred_naive_bt,
        "Simple Exponential Smoothing (SES)": pred_ses_bt,
        "Damped Holt Exponential Smoothing": pred_holt_bt,
        "Ridge (Post-Novelty Decay + Day-of-Week)": pred_ridge_bt,
    }

    eval_rows = []
    for name, p_daily in model_preds_bt.items():
        m_daily = _compute_error_metrics(test_y, p_daily)
        p_wk = np.array([p_daily[:7].sum(), p_daily[7:].sum()])
        m_wk = _compute_error_metrics(actual_wk_bt, p_wk)
        eval_rows.append(
            {
                "model": name,
                "daily_MAE": round(m_daily["MAE"], 2),
                "daily_RMSE": round(m_daily["RMSE"], 2),
                "daily_MAPE_pct": round(m_daily["MAPE_pct"], 2),
                "weekly_MAE": round(m_wk["MAE"], 1),
                "weekly_MAPE_pct": round(m_wk["MAPE_pct"], 2),
            }
        )
    eval_df = pd.DataFrame(eval_rows).sort_values("weekly_MAPE_pct").reset_index(drop=True)
    best_model_name = str(eval_df.iloc[0]["model"])

    # Refit all models on full 56 days and generate 28-day (4-week) forecast (Weeks 17–20)
    horizon_days = horizon_weeks * 7
    future_dates = pd.date_range(
        daily["order_date"].max() + pd.Timedelta(days=1),
        periods=horizon_days,
        freq="D",
    )
    future_idx = np.arange(n_days, n_days + horizon_days)
    future_dow = future_dates.dayofweek.to_numpy()

    fc_naive = np.full(horizon_days, float(np.mean(y[-28:])))
    ses_full = ExponentialSmoothing(y, trend=None, seasonal=None).fit(optimized=True)
    fc_ses = np.asarray(ses_full.forecast(horizon_days), dtype=float)

    holt_full = ExponentialSmoothing(
        y, trend="add", damped_trend=True, seasonal=None
    ).fit(optimized=True)
    fc_holt = np.asarray(holt_full.forecast(horizon_days), dtype=float)

    X_full = _make_ridge_features(daily["day_idx"].to_numpy(), daily["dow"].to_numpy())
    X_fut = _make_ridge_features(future_idx, future_dow)
    ridge_full = Ridge(alpha=5.0).fit(X_full, y)
    fc_ridge = ridge_full.predict(X_fut)

    fc_map = {
        "Naive 4-Week Rolling Mean (Baseline)": (fc_naive, y[-28:] - np.mean(y[-28:])),
        "Simple Exponential Smoothing (SES)": (fc_ses, y - ses_full.fittedvalues),
        "Damped Holt Exponential Smoothing": (fc_holt, y - holt_full.fittedvalues),
        "Ridge (Post-Novelty Decay + Day-of-Week)": (fc_ridge, y - ridge_full.predict(X_full)),
    }

    best_daily_fc, best_resid = fc_map[best_model_name]
    daily_sigma = float(np.std(best_resid, ddof=1))

    # Build daily forecast DataFrame with expanding prediction intervals
    future_df = pd.DataFrame(
        {
            "order_date": future_dates,
            "week_num": 17 + (np.arange(horizon_days) // 7),
            "forecast_orders": np.maximum(best_daily_fc, 0.0),
            "baseline_orders": np.maximum(fc_naive, 0.0),
        }
    )
    # Weekly aggregation (7-day sum sigma grows mildly with horizon h: sqrt(7 * (1 + 0.15*(h-1))))
    hist_weekly = (
        daily.groupby("week_num", as_index=False)
        .agg(
            week_start=("order_date", "min"),
            orders=("orders", "sum"),
        )
    )
    hist_weekly["type"] = "Historical"
    hist_weekly["week_label"] = hist_weekly["week_num"].apply(lambda w: f"W{int(w):02d}")
    hist_weekly["ci_80_low"] = np.nan
    hist_weekly["ci_80_high"] = np.nan
    hist_weekly["ci_95_low"] = np.nan
    hist_weekly["ci_95_high"] = np.nan
    hist_weekly["baseline_orders"] = np.nan

    fc_weekly_rows = []
    for h_idx, (wk, grp) in enumerate(future_df.groupby("week_num"), start=1):
        pt = float(grp["forecast_orders"].sum())
        base_pt = float(grp["baseline_orders"].sum())
        # Weekly uncertainty from daily residual std + horizon uncertainty scaling
        wk_sigma = daily_sigma * np.sqrt(7.0) * np.sqrt(1.0 + 0.25 * (h_idx - 1))
        fc_weekly_rows.append(
            {
                "week_num": int(wk),
                "week_start": grp["order_date"].min(),
                "orders": round(pt, 1),
                "type": "Forecast",
                "week_label": f"W{int(wk):02d} (F)",
                "ci_80_low": round(max(pt - 1.2816 * wk_sigma, 0.0), 1),
                "ci_80_high": round(pt + 1.2816 * wk_sigma, 1),
                "ci_95_low": round(max(pt - 1.96 * wk_sigma, 0.0), 1),
                "ci_95_high": round(pt + 1.96 * wk_sigma, 1),
                "baseline_orders": round(base_pt, 1),
            }
        )
    fc_weekly = pd.DataFrame(fc_weekly_rows)
    combined_weekly = pd.concat([hist_weekly, fc_weekly], ignore_index=True)

    return {
        "best_model": best_model_name,
        "evaluation_table": eval_df,
        "historical_daily": daily,
        "forecast_daily": future_df,
        "combined_weekly": combined_weekly,
        "forecast_weekly": fc_weekly,
        "total_4w_forecast": float(fc_weekly["orders"].sum()),
        "total_4w_ci95_low": float(fc_weekly["ci_95_low"].sum()),
        "total_4w_ci95_high": float(fc_weekly["ci_95_high"].sum()),
        "total_4w_baseline": float(fc_weekly["baseline_orders"].sum()),
        "limitations": [
            "Only 8 post-launch weeks (56 days) of historical night demand are available, preventing annual or festival seasonality estimation.",
            "Weeks 9–15 include a temporary Free-Delivery novelty spike (+36.6% in W9 decaying to 0% in W16); ending Free Delivery permanently may shift steady-state demand downward by 0%–8%.",
            "Prediction intervals reflect statistical residual variance and do not incorporate structural shocks (store closures, pricing changes, or competitor promotions).",
        ],
    }
