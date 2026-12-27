"""Universal Decision Intelligence: Insight Mining, Decision Ranking, What-If Simulator & Forecasting."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from src.universal.profiler import classify_columns, infer_business_domain
from src.universal.workspace import DatasetRecord, UniversalWorkspace


def generate_structured_insights(
    workspace: UniversalWorkspace, rec: DatasetRecord
) -> List[Dict[str, Any]]:
    """Deterministically mine evidence-backed business insights with strict correlation/causation discipline."""
    t0 = time.perf_counter()
    df = rec.active_df
    roles = rec.profile["roles"] if rec.profile else classify_columns(df)
    dom = rec.profile["domain_info"] if rec.profile else infer_business_domain(df, roles)
    key_cols = dom["key_columns"]
    measures = roles["measures"]
    dims = roles["dimensions"]
    dates = roles["dates"]

    insights: List[Dict[str, Any]] = []

    # 1. Revenue vs Profit divergence (if both exist)
    rev_c, prof_c, cost_c = key_cols.get("revenue"), key_cols.get("profit"), key_cols.get("cost")
    if rev_c and (prof_c or cost_c) and dates:
        dcol = dates[0]
        tmp = df.copy()
        tmp[dcol] = pd.to_datetime(tmp[dcol], errors="coerce", format="mixed")
        tmp = tmp.dropna(subset=[dcol]).sort_values(dcol)
        if len(tmp) >= 10:
            mid = len(tmp) // 2
            first, second = tmp.iloc[:mid], tmp.iloc[mid:]
            r1 = float(pd.to_numeric(first[rev_c], errors="coerce").sum())
            r2 = float(pd.to_numeric(second[rev_c], errors="coerce").sum())
            if prof_c:
                p1 = float(pd.to_numeric(first[prof_c], errors="coerce").sum())
                p2 = float(pd.to_numeric(second[prof_c], errors="coerce").sum())
            else:
                p1 = r1 - float(pd.to_numeric(first[cost_c], errors="coerce").sum())
                p2 = r2 - float(pd.to_numeric(second[cost_c], errors="coerce").sum())
            r_chg = ((r2 - r1) / abs(r1) * 100.0) if r1 else 0.0
            p_chg = ((p2 - p1) / abs(p1) * 100.0) if p1 else 0.0
            m1 = (p1 / r1 * 100.0) if r1 else 0.0
            m2 = (p2 / r2 * 100.0) if r2 else 0.0
            if r_chg > 0 and p_chg < 0:
                obs = f"{rev_c} grew {r_chg:+.1f}% in the second half while profitability declined {p_chg:+.1f}% (margin compressed from {m1:.1f}% to {m2:.1f}%)."
                impl = "Top-line expansion is being offset by rising unit costs or heavier discounting."
            else:
                obs = f"Across the second half of `{dcol}`, `{rev_c}` shifted {r_chg:+.1f}% and margin shifted from {m1:.1f}% to {m2:.1f}%."
                impl = "Tracks whether scale is expanding or compressing operating leverage."
            insights.append(
                {
                    "title": "Revenue vs Profitability Trajectory",
                    "severity": "warn" if m2 < m1 else "pos",
                    "observation": obs,
                    "evidence": f"First half {rev_c}: {r1:,.0f} (margin {m1:.1f}%) → Second half {rev_c}: {r2:,.0f} (margin {m2:.1f}%).",
                    "possible_explanation": "Changes in product mix, discount depth, or variable operating costs across periods.",
                    "implication": impl,
                    "next_step": "Break down margin change by top category/region in Exploratory Analysis to isolate the driver.",
                    "limitations": "Split-half descriptive comparison; does not control for seasonality or external shocks.",
                }
            )

    # 2. Concentration / Pareto insight on primary dimension & measure
    if dims and measures:
        dcol, mcol = dims[0], measures[0]
        grp = df.groupby(dcol, observed=True)[mcol].agg(["sum", "mean", "count"]).sort_values("sum", ascending=False)
        tot = float(grp["sum"].sum())
        if len(grp) >= 2 and tot != 0:
            top_name = str(grp.index[0])
            top_share = float(grp["sum"].iloc[0] / tot * 100.0)
            bot_name = str(grp.index[-1])
            bot_share = float(grp["sum"].iloc[-1] / tot * 100.0)
            insights.append(
                {
                    "title": f"Concentration Risk & Leader in `{dcol}`",
                    "severity": "cyan",
                    "observation": f"'{top_name}' contributes {top_share:.1f}% of total `{mcol}`, compared to {bot_share:.1f}% for '{bot_name}'.",
                    "evidence": f"'{top_name}': {grp['sum'].iloc[0]:,.1f} ({int(grp['count'].iloc[0]):,} rows, avg {grp['mean'].iloc[0]:,.2f}) vs '{bot_name}': {grp['sum'].iloc[-1]:,.1f}.",
                    "possible_explanation": "Higher demand volume, higher unit pricing, or broader distribution in the leading segment.",
                    "implication": "High concentration creates revenue dependency if the leading segment softens, while under-performing segments may tie up fixed capacity.",
                    "next_step": f"Audit unit economics and growth momentum in '{top_name}' vs '{bot_name}' before reallocating budget.",
                    "limitations": "Observational cross-section; verify fixed overhead per segment before cutting smaller segments.",
                }
            )

    # 3. Profitability / Cost outlier across categories
    if dims and (prof_c or (rev_c and cost_c)):
        dcol = dims[0]
        tmp = df.copy()
        if prof_c:
            tmp["_m_val"] = pd.to_numeric(tmp[prof_c], errors="coerce")
        else:
            tmp["_m_val"] = pd.to_numeric(tmp[rev_c], errors="coerce") - pd.to_numeric(tmp[cost_c], errors="coerce")
        p_grp = tmp.groupby(dcol, observed=True)["_m_val"].agg(["sum", "mean", "count"]).sort_values("mean")
        if len(p_grp) >= 2:
            worst = p_grp.iloc[0]
            best = p_grp.iloc[-1]
            insights.append(
                {
                    "title": f"Unit Margin Dispersion Across `{dcol}`",
                    "severity": "neg" if worst["mean"] < 0 else "warn",
                    "observation": f"'{p_grp.index[0]}' records the lowest average margin ({worst['mean']:,.2f}/row) vs '{p_grp.index[-1]}' ({best['mean']:,.2f}/row).",
                    "evidence": f"Spread of {best['mean'] - worst['mean']:,.2f} per record across {len(p_grp)} `{dcol}` groups.",
                    "possible_explanation": "Differences in pricing power, discounting, cost structure, or order scale across segments.",
                    "implication": "Targeted pricing or cost intervention in the lowest-margin segment offers higher ROI than uniform changes.",
                    "next_step": "Simulate a targeted cost reduction or price adjustment in the Scenario Simulator.",
                    "limitations": "Reflects variable/reported margin in the dataset; unallocated corporate overhead is excluded.",
                }
            )

    # 4. Statistical anomaly detection on primary measure
    if measures:
        mcol = measures[0]
        s = pd.to_numeric(df[mcol], errors="coerce").dropna()
        if len(s) >= 20:
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            iqr = q3 - q1
            if iqr > 0:
                hi_fence = q3 + 3.0 * iqr
                anoms = df[pd.to_numeric(df[mcol], errors="coerce") > hi_fence]
                if len(anoms) > 0:
                    insights.append(
                        {
                            "title": f"Extreme High-Value Anomalies Detected in `{mcol}`",
                            "severity": "warn",
                            "observation": f"{len(anoms):,} records ({100.0 * len(anoms) / len(df):.2f}%) exceed the 3×IQR upper fence ({hi_fence:,.2f}).",
                            "evidence": f"Max observed `{mcol}` is {float(s.max()):,.2f} vs median {float(s.median()):,.2f} ({float(s.max() / max(s.median(), 1e-6)):.1f}× median).",
                            "possible_explanation": "Could represent legitimate bulk/enterprise orders OR data entry / currency-unit errors.",
                            "implication": "Unchecked extreme values inflate arithmetic means and distort regression/forecasting models.",
                            "next_step": "Inspect flagged rows in Data Studio using 'Find unusual transactions' before deciding to keep or cap.",
                            "limitations": "IQR flagging is purely statistical and cannot confirm business validity without domain verification.",
                        }
                    )

    # 5. Entity repeat / retention signal
    ent_col = key_cols.get("entity_id")
    if ent_col and ent_col in df.columns:
        cnts = df.groupby(ent_col).size()
        rep_pct = float((cnts >= 2).mean() * 100.0)
        one_time_pct = 100.0 - rep_pct
        insights.append(
            {
                "title": f"Entity Repeat Behaviour (`{ent_col}`)",
                "severity": "pos" if rep_pct >= 50 else "warn",
                "observation": f"{rep_pct:.1f}% of {len(cnts):,} unique `{ent_col}` entities appear 2+ times (mean {cnts.mean():.2f} records/entity).",
                "evidence": f"One-time entities: {one_time_pct:.1f}% ({int((cnts == 1).sum()):,}); Power entities (top 10%): ≥ {int(cnts.quantile(0.90))} records.",
                "possible_explanation": "Reflects customer stickiness, subscription cadence, or repeat purchase cycle within the observed window.",
                "implication": "Lifting one-time buyers to a second transaction often yields faster payback than cold acquisition.",
                "next_step": "Compare average value of repeat vs one-time entities in Exploratory Analysis.",
                "limitations": "Repeat rate depends on observation window length; newly acquired entities have less time to repeat.",
            }
        )

    workspace.record_perf("Insight Mining", (time.perf_counter() - t0) * 1000.0, f"{len(insights)} insights")
    return insights


def compare_business_decisions(
    rec: DatasetRecord,
    priorities: List[str],
) -> pd.DataFrame:
    """Compare concrete business decisions ranked by user-selected strategic priorities."""
    df = rec.active_df
    roles = rec.profile["roles"] if rec.profile else classify_columns(df)
    dom = rec.profile["domain_info"] if rec.profile else infer_business_domain(df, roles)
    kc = dom["key_columns"]

    rev_c, cost_c, disc_c, prof_c = kc.get("revenue"), kc.get("cost"), kc.get("discount"), kc.get("profit")
    tot_rev = float(pd.to_numeric(df[rev_c], errors="coerce").sum()) if rev_c and rev_c in df.columns else None
    tot_cost = float(pd.to_numeric(df[cost_c], errors="coerce").sum()) if cost_c and cost_c in df.columns else None
    tot_disc = float(pd.to_numeric(df[disc_c], errors="coerce").sum()) if disc_c and disc_c in df.columns else None

    options = [
        {
            "Decision Option": "Targeted 5% Price / Fee Optimization on Top Segment",
            "Quantified Impact": (
                f"Est. +{tot_rev * 0.05 * 0.85:,.0f} revenue (assuming −15% elasticity offset)"
                if tot_rev is not None
                else "Cannot quantify reliably — no revenue/price column detected."
            ),
            "Evidence & Assumptions": (
                f"Based on total `{rev_c}` = {tot_rev:,.0f}; assumes low-to-moderate price elasticity."
                if tot_rev is not None
                else "Requires revenue and volume fields."
            ),
            "Trade-offs & Risks": "Risk of volume churn if customers are price-sensitive or competitors undercut.",
            "scores": {"Profitability": 95, "Revenue Growth": 70, "Retention": 45, "Efficiency": 80, "Customer Satisfaction": 40, "Risk Reduction": 65},
        },
        {
            "Decision Option": "10% Operating / Unit Cost Reduction in Low-Margin Segments",
            "Quantified Impact": (
                f"Direct +{tot_cost * 0.10:,.0f} margin savings (0% volume loss assumed)"
                if tot_cost is not None
                else "Cannot quantify reliably — no cost/expense column detected."
            ),
            "Evidence & Assumptions": (
                f"Based on total `{cost_c}` = {tot_cost:,.0f}; requires operational renegotiation or consolidation."
                if tot_cost is not None
                else "Requires explicit cost or expense columns."
            ),
            "Trade-offs & Risks": "Over-cutting costs can degrade service quality, SLA, or fulfillment reliability.",
            "scores": {"Profitability": 92, "Revenue Growth": 35, "Retention": 60, "Efficiency": 96, "Customer Satisfaction": 55, "Risk Reduction": 85},
        },
        {
            "Decision Option": "Tighten Blanket Discounts (Cut Unprofitable Promo Spend by 25%)",
            "Quantified Impact": (
                f"Recovers +{tot_disc * 0.25:,.0f} in waived margin"
                if tot_disc is not None
                else "Cannot quantify reliably — no discount/promo column detected."
            ),
            "Evidence & Assumptions": (
                f"Observed `{disc_c}` spend = {tot_disc:,.0f}; assumes promo-driven lift decays over time."
                if tot_disc is not None
                else "Requires discount/promo tracking."
            ),
            "Trade-offs & Risks": "May reduce short-term order volume among discount-sensitive cohorts.",
            "scores": {"Profitability": 88, "Revenue Growth": 45, "Retention": 55, "Efficiency": 85, "Customer Satisfaction": 50, "Risk Reduction": 82},
        },
        {
            "Decision Option": "Retention Program Targeting One-Time Buyers",
            "Quantified Impact": (
                f"Lifting repeat frequency +10% yields ~+{tot_rev * 0.06:,.0f} incremental value (illustrative)"
                if tot_rev is not None
                else "Cannot quantify reliably without entity ID & revenue columns."
            ),
            "Evidence & Assumptions": "Requires A/B test to validate incremental lift vs organic repeat baseline.",
            "Trade-offs & Risks": "Incentive cost can exceed LTV uplift if poorly targeted (novelty decay risk).",
            "scores": {"Profitability": 72, "Revenue Growth": 82, "Retention": 96, "Efficiency": 70, "Customer Satisfaction": 90, "Risk Reduction": 75},
        },
        {
            "Decision Option": "Increase Acquisition Marketing / Expand Into New Segment",
            "Quantified Impact": "Cannot estimate reliably from historical data (CAC & market elasticity not in dataset).",
            "Evidence & Assumptions": "Requires external acquisition cost (CAC) and addressable-market inputs.",
            "Trade-offs & Risks": "High upfront burn risk if existing unit economics are not yet positive.",
            "scores": {"Profitability": 40, "Revenue Growth": 94, "Retention": 55, "Efficiency": 45, "Customer Satisfaction": 65, "Risk Reduction": 35},
        },
    ]

    active_prios = priorities if priorities else ["Profitability"]
    rows = []
    for opt in options:
        weighted = float(np.mean([opt["scores"].get(p, 50) for p in active_prios]))
        top_aligned = sorted(active_prios, key=lambda p: -opt["scores"].get(p, 0))
        rows.append(
            {
                "Priority Score": round(weighted, 1),
                "Decision Option": opt["Decision Option"],
                "Quantified Impact (From Data)": opt["Quantified Impact"],
                "Evidence & Assumptions": opt["Evidence & Assumptions"],
                "Trade-offs & Risks": opt["Trade-offs & Risks"],
                "Best Aligned With": ", ".join(top_aligned[:2]),
            }
        )
    return pd.DataFrame(rows).sort_values("Priority Score", ascending=False).reset_index(drop=True)


def run_universal_scenario(
    rec: DatasetRecord,
    *,
    value_col: str,
    cost_col: Optional[str] = None,
    discount_col: Optional[str] = None,
    price_change_pct: float = 0.0,
    volume_change_pct: float = 0.0,
    cost_change_pct: float = 0.0,
    discount_change_pct: float = 0.0,
    extra_fixed_spend: float = 0.0,
) -> Dict[str, Any]:
    """Deterministic what-if scenario engine over any dataset's selected value/cost columns."""
    df = rec.active_df
    base_rows = len(df)
    base_val = float(pd.to_numeric(df[value_col], errors="coerce").sum())
    base_cost = float(pd.to_numeric(df[cost_col], errors="coerce").sum()) if cost_col and cost_col in df.columns else 0.0
    base_disc = float(pd.to_numeric(df[discount_col], errors="coerce").sum()) if discount_col and discount_col in df.columns else 0.0
    base_net = base_val - base_disc - base_cost

    vol_mult = 1.0 + volume_change_pct / 100.0
    price_mult = 1.0 + price_change_pct / 100.0
    cost_mult = 1.0 + cost_change_pct / 100.0
    disc_mult = 1.0 + discount_change_pct / 100.0

    sim_rows = base_rows * vol_mult
    sim_val = base_val * vol_mult * price_mult
    sim_cost = base_cost * vol_mult * cost_mult + extra_fixed_spend
    sim_disc = base_disc * vol_mult * disc_mult
    sim_net = sim_val - sim_disc - sim_cost

    def _pct(new: float, old: float) -> float:
        return ((new - old) / abs(old) * 100.0) if old != 0 else 0.0

    return {
        "is_hypothetical": True,
        "baseline": {"volume": base_rows, "value": base_val, "discount": base_disc, "cost": base_cost, "net_margin": base_net},
        "simulated": {"volume": sim_rows, "value": sim_val, "discount": sim_disc, "cost": sim_cost, "net_margin": sim_net},
        "delta": {
            "volume": sim_rows - base_rows,
            "volume_pct": _pct(sim_rows, base_rows),
            "value": sim_val - base_val,
            "value_pct": _pct(sim_val, base_val),
            "cost": sim_cost - base_cost,
            "cost_pct": _pct(sim_cost, base_cost),
            "net_margin": sim_net - base_net,
            "net_margin_pct": _pct(sim_net, base_net),
        },
        "assumptions": [
            f"Applies uniform {price_change_pct:+.1f}% price/unit-value change and {volume_change_pct:+.1f}% volume shift.",
            f"Scales `{cost_col}` by {cost_change_pct:+.1f}% plus {extra_fixed_spend:,.0f} fixed spend." if cost_col else f"No cost column selected; fixed spend delta = {extra_fixed_spend:,.0f}.",
            "Hypothetical sensitivity calculation—NOT a statistical forecast or causal guarantee.",
        ],
    }


def run_universal_forecast_and_anomalies(
    workspace: UniversalWorkspace,
    rec: DatasetRecord,
    date_col: str,
    target_col: str,
    horizon_periods: int = 6,
) -> Dict[str, Any]:
    """Validate time-series suitability, compare Holt/Linear vs Naive baseline, and flag anomalies."""
    t0 = time.perf_counter()
    df = rec.active_df[[date_col, target_col]].copy()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce", format="mixed")
    df[target_col] = pd.to_numeric(df[target_col], errors="coerce")
    df = df.dropna().sort_values(date_col)

    if len(df) < 12:
        return {
            "suitable": False,
            "reason": f"Insufficient time-series observations ({len(df)} valid rows; need at least 12 time points for reliable forecasting).",
        }

    span_days = (df[date_col].max() - df[date_col].min()).days
    if span_days < 10:
        return {
            "suitable": False,
            "reason": f"Time span is only {span_days} days—too short to model trend or seasonality without overfitting.",
        }

    freq = "ME" if span_days > 365 else ("W-MON" if span_days > 60 else "D")
    freq_name = "Monthly" if freq == "ME" else ("Weekly" if freq == "W-MON" else "Daily")
    ts = df.set_index(date_col)[target_col].resample(freq).sum().reset_index()
    ts.columns = ["period", "actual"]

    if len(ts) < 8:
        return {
            "suitable": False,
            "reason": f"Aggregating at {freq_name} frequency yields only {len(ts)} periods (minimum 8 required for holdout validation).",
        }

    # Anomaly detection via robust rolling/median Z-score (MAD)
    y = ts["actual"].to_numpy(dtype=float)
    med = float(np.median(y))
    mad = float(np.median(np.abs(y - med)))
    robust_z = (0.6745 * (y - med) / mad) if mad > 0 else np.zeros_like(y)
    ts["robust_z"] = np.round(robust_z, 2)
    ts["is_anomaly"] = np.abs(robust_z) >= 2.8
    ts["anomaly_reason"] = np.where(
        ts["is_anomaly"],
        np.where(robust_z > 0, "Significantly above median trajectory (|z| >= 2.8)", "Significantly below median trajectory (|z| >= 2.8)"),
        "",
    )

    # Holdout validation (last 20%, min 2 periods)
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    n = len(y)
    h_bt = max(2, min(4, n // 4))
    tr, te = y[:-h_bt], y[-h_bt:]

    def _mape(a: np.ndarray, p: np.ndarray) -> float:
        return float(np.mean(np.abs(a - p) / np.maximum(np.abs(a), 1.0)) * 100.0)

    def _mae(a: np.ndarray, p: np.ndarray) -> float:
        return float(np.mean(np.abs(a - p)))

    # 1. Naive last-4-period mean baseline
    p_naive_bt = np.full(h_bt, float(np.mean(tr[-min(4, len(tr)):])))
    # 2. Damped Holt Exponential Smoothing
    try:
        holt_bt = ExponentialSmoothing(tr, trend="add", damped_trend=True, seasonal=None).fit(optimized=True)
        p_holt_bt = np.asarray(holt_bt.forecast(h_bt), dtype=float)
    except Exception:
        p_holt_bt = p_naive_bt
    # 3. Linear Trend OLS
    x_tr = np.arange(len(tr), dtype=float)
    slope, intercept = np.polyfit(x_tr, tr, 1)
    p_lin_bt = intercept + slope * np.arange(len(tr), len(tr) + h_bt, dtype=float)

    eval_rows = [
        {"Model": "Naive Rolling Mean (Baseline)", "MAE": round(_mae(te, p_naive_bt), 2), "MAPE (%)": round(_mape(te, p_naive_bt), 2)},
        {"Model": "Damped Holt Exponential Smoothing", "MAE": round(_mae(te, p_holt_bt), 2), "MAPE (%)": round(_mape(te, p_holt_bt), 2)},
        {"Model": "Linear Trend (OLS)", "MAE": round(_mae(te, p_lin_bt), 2), "MAPE (%)": round(_mape(te, p_lin_bt), 2)},
    ]
    eval_df = pd.DataFrame(eval_rows).sort_values("MAPE (%)").reset_index(drop=True)
    best_model = str(eval_df.iloc[0]["Model"])

    # Fit winning model on full series
    if best_model == "Damped Holt Exponential Smoothing":
        try:
            fit_full = ExponentialSmoothing(y, trend="add", damped_trend=True, seasonal=None).fit(optimized=True)
            fc_vals = np.asarray(fit_full.forecast(horizon_periods), dtype=float)
            resid = y - np.asarray(fit_full.fittedvalues, dtype=float)
        except Exception:
            fc_vals = np.full(horizon_periods, float(np.mean(y[-4:])))
            resid = y - np.mean(y)
    elif best_model == "Linear Trend (OLS)":
        s_full, i_full = np.polyfit(np.arange(n, dtype=float), y, 1)
        fc_vals = i_full + s_full * np.arange(n, n + horizon_periods, dtype=float)
        resid = y - (i_full + s_full * np.arange(n, dtype=float))
    else:
        fc_vals = np.full(horizon_periods, float(np.mean(y[-min(4, n):])))
        resid = y - float(np.mean(y[-min(4, n):]))

    sigma = float(np.std(resid, ddof=1)) if len(resid) > 1 else 0.0
    future_dates = pd.date_range(ts["period"].max(), periods=horizon_periods + 1, freq=freq)[1:]
    base_fc = np.full(horizon_periods, float(np.mean(y[-min(4, n):])))

    fc_rows = []
    for h_idx, (dt, pt, bp) in enumerate(zip(future_dates, fc_vals, base_fc), start=1):
        band = sigma * np.sqrt(1.0 + 0.25 * (h_idx - 1))
        fc_rows.append(
            {
                "period": dt,
                "forecast": round(float(pt), 2),
                "ci_95_low": round(float(pt - 1.96 * band), 2),
                "ci_95_high": round(float(pt + 1.96 * band), 2),
                "baseline": round(float(bp), 2),
            }
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    workspace.record_perf("Universal Forecast", elapsed_ms, f"{target_col} ({freq_name}, {best_model})")

    return {
        "suitable": True,
        "freq_name": freq_name,
        "best_model": best_model,
        "historical": ts,
        "forecast": pd.DataFrame(fc_rows),
        "evaluation": eval_df,
        "anomalies": ts[ts["is_anomaly"]].copy(),
        "assumptions": [
            f"Aggregated `{target_col}` at {freq_name} frequency across {len(ts)} historical periods (holdout = last {h_bt} periods).",
            "Prediction intervals reflect historical residual volatility and assume no structural regime shifts.",
        ],
    }
