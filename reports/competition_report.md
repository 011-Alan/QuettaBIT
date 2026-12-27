# QuettaBIT — Zippto Night Owl Competition Report

**Platform:** QuettaBIT (*"Every bit of data. A bigger picture."*)  
**Client Analyzed:** Zippto (10-Minute Grocery Delivery)  
**Dataset:** Zippto Night Owl v1.1 (16 Weeks: 3 August 2026 – 22 November 2026 IST)  
**Track:** Data Analyst (Gen AI)

---

## 1. Executive Summary

Zippto launched **Night Owl** (00:00–04:00 IST delivery across 16 night-enabled dark stores in Bengaluru, Mumbai, Gurugram, and Hyderabad) on **28 September 2026 (Week 9)** alongside a customer-level **Free-Delivery A/B Experiment** (₹0 vs ₹25 night delivery fee across 42,000 customers).

Using **QuettaBIT**—a modular Python, DuckDB, Plotly, SciPy/Statsmodels, and Gemini-assisted BI platform—we cleaned 340,249 raw order rows into **316,981 verified delivered orders**, reconciled complete unit economics including all 896 store-nights of fixed overhead, answered all 12 mandatory business questions with 100% SQL-to-Pandas parity, and evaluated the causal impact of the free-delivery experiment.

**Core Verdict:** Night Owl loses **−₹631,513 (−₹21.52/order)** in aggregate over Weeks 9–16, **not** because night delivery is structurally broken, but because of **(a)** over-provisioned store footprints in low-density cities (Hyderabad & Gurugram = 83.8% of total losses) and **(b)** a value-destructive Free-Delivery promotion whose lift decayed from **+36.57% in Week 9 to −0.03% in Week 16**. Ending Free Delivery and consolidating Hyderabad & Gurugram from 4 to 2 night hubs flips Night Owl into **+₹90,504 (+₹3.44/order)** standalone contribution margin over 8 weeks.

---

## 2. Data Quality & Cleaning Audit

Raw `orders.csv` contains **340,249 rows** across 15 columns. Our reproducible pipeline (`src/data_cleaning.py`) preserves raw files untouched and fixes all five planted issues:

| # | Planted Issue | Affected Rows | Detection Method | Cleaning Action | Before → After | Reason |
|---|---|---:|---|---|---|---|
| 1 | **Mixed UTC & IST Timestamps** | **102,224** (30.04%) | Trailing ISO-8601 `'Z'` matched 100% with `source_system == 'legacy_pos'`. | Parsed UTC, converted to `Asia/Kolkata` (+05:30), stored unified `created_at_ist`. | 340,249 → 340,249 | Night window (00:00–04:00) and launch cutoff (28 Sep 2026 00:00) are defined in IST. |
| 2 | **Inconsistent City Spellings** | **102,359** | Inspected 13 raw `city` values vs 4 canonical cities in `stores.csv`. | Normalized (`Bangalore`/`BLR`/`bengaluru`→Bengaluru, `Bombay`/`mumbai`→Mumbai, `Gurgaon`/`gurugram`→Gurugram, `Hyd`/`hyderabad`→Hyderabad). | 340,249 → 340,249 (0 mismatches with `stores.csv`) | Prevents fragmented city GMV/margin totals without merging distinct cities. |
| 3 | **Duplicate Order Rows** | **3,702** total (**3,685** non-test + 17 QA test dupes) | Grouped by `order_id`; verified all 3,702 duplicates are 100% identical across all business fields after IST & city cleaning (1,133 exact string dupes + 2,569 cross-system `app`/`legacy_pos` dupes). | Deduplicated deterministically on `order_id` preferring canonical `app` records (3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED). | 340,249 → 336,547 | Eliminates double-counting of orders, GMV, refunds, and rider costs. |
| 4 | **QA Test Orders** | **900** unique (917 raw rows) | Checked `is_test == True` (100% overlap with `customer_id == 'C_TEST_QA'`, `T*` order IDs, ₹1.00 GMV). | Excluded all `is_test == True` rows from analytical tables. | 336,547 → 335,647 | Prevents synthetic ₹1 QA orders from distorting volume and AOV. |
| 5 | **Refunds & Cancelled Orders** | **10,005** REFUNDED + **8,661** CANCELLED | Inspected `status` and negative `gmv` on `<order_id>-R` rows. | Separated REFUNDED & CANCELLED from DELIVERED; linked **100% (10,005/10,005)** of refunds back to original delivered `order_id`. | 335,647 → **316,981 DELIVERED** | Prevents negative refund rows from counting as orders and fixes the 6-hour refund timestamp lag. |

### Critical Audit Discovery: The 360-Minute Refund Lag Trap
Every single `REFUNDED` row is timestamped **exactly 360 minutes (6 hours)** after its original delivered order:
- **100% of night-order refunds (1,357 / 1,357)** carry daytime refund timestamps (06:00–09:59 IST).
- **1,459 evening daytime-order refunds** carry night refund timestamps (00:00–03:59 IST).
- **33 pre-launch Sept 27 orders** carry post-launch Sept 28 refund timestamps, and **36 Nov 22 orders** carry Nov 23 refund timestamps (`max = 2026-11-23 05:03:47`).

Linking refunds via `REPLACE(order_id, '-R', '')` guarantees that every refund inherits the original order's launch status and Day/Night classification. All **12 automated validation checks** in `src/validation.py` pass with zero errors.

---

## 3. All 12 Mandatory Business Questions & Verified Answers

Every answer below is produced by live DuckDB SQL (`sql/business_queries.sql`) and cross-verified against independent Pandas calculations (`tests/test_analytics.py`):

| Q# | Business Question | Verified Answer | Key Filters & Scope |
|---|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks)? | **316,981 delivered orders** | All 16 weeks (2026-08-03 to 2026-11-22 IST); `status = 'DELIVERED'`; deduped; `is_test = FALSE`. |
| **Q2** | Net GMV (GMV minus refunds) by city since launch, ranked? | **#1 Bengaluru: ₹32,123,771.74** · **#2 Mumbai: ₹29,164,027.49** · **#3 Gurugram: ₹17,017,372.66** · **#4 Hyderabad: ₹16,815,852.52** | Post-launch delivered orders (`>= 2026-09-28 00:00 IST`); linked refunds by `orig_order_id`. |
| **Q3** | Percentage of orders since launch that are night orders? | **16.89%** (29,343 / 173,726 orders) | Post-launch delivered orders; Night = `00:00–03:59 IST`, Day = `04:00–23:59 IST`. |
| **Q4** | Average Order Value (GMV) for night and day orders since launch? | **Night: ₹475.08** \| **Day: ₹575.30** | Post-launch delivered orders; gross GMV before discounts/refunds. |
| **Q5** | On-time delivery % for night and day orders since launch? | **Night: 80.31%** \| **Day: 66.58%** | `delivered_minutes <= promised_minutes` (15m night SLA vs 10m day SLA; mean delivery 12.51m vs 9.12m). |
| **Q6** | Contribution margin per order for night and day orders since launch? | **Night: −₹21.52/order** \| **Day: +₹97.17/order** | Official `cost_sheet.json` formula + complete night store cost (`16 × 56 × ₹2,300 = ₹2,060,800`). |
| **Q7** | Which city has the most negative contribution margin per night order? | **Hyderabad (−₹52.14/order)** *(followed by Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77)* | Post-launch night orders; 4 night stores × 56 nights × ₹2,300 = ₹515,200 per city. |
| **Q8** | Night repeat rate (% of night customers with ≥ 2 night orders since launch)? | **85.72%** (7,687 / 8,968 night customers) | Customers with ≥ 1 cleaned delivered night order since launch. |
| **Q9** | Refund rate (refunded GMV / GMV) for night and day orders since launch? | **Night: 2.72%** (₹378,998 / ₹13.94M) \| **Day: 1.81%** (₹1.50M / ₹83.06M) | Post-launch delivered orders; refunds linked to original `order_id`. |
| **Q10** | How many duplicate order rows were removed? | **3,702 duplicate rows** *(3,685 excluding 17 QA test duplicates)* | All 340,249 raw rows deduped on `order_id` (`COUNT(*) - COUNT(DISTINCT order_id)`). |
| **Q11** | How many raw rows have timestamps in UTC? | **102,224 raw rows** (30.04% of raw dataset) | All raw rows ending in `'Z'` (`source_system = 'legacy_pos'`). |
| **Q12** | Experiment: night orders per assigned user (free-delivery vs control) & % lift? | **Free Delivery: 0.7467** \| **Control: 0.6501** \| **Lift: +14.85%** | All 42,000 assigned users (21,098 FD vs 20,902 Control); post-launch night orders. |

---

## 4. Unit Economics & Profitability Deep-Dive

### Complete 10-Step P&L Build-Up (Since Launch: Weeks 9–16)

| P&L Line Item | Night Total (₹) | Night / Order (₹) | Day Total (₹) | Day / Order (₹) |
|---|---:|---:|---:|---:|
| **Delivered Orders** | **29,343** | — | **144,383** | — |
| 1. Gross GMV | 13,940,154 | 475.08 | 83,063,651 | 575.30 |
| 2. Promo Discounts | 318,079 | 10.84 | 1,693,107 | 11.73 |
| 3. Net GMV (GMV − Discount) | 13,622,075 | 464.24 | 81,370,544 | 563.57 |
| 4. Gross Margin on Goods (22%) | 2,996,857 | 102.13 | 17,901,520 | 123.99 |
| 5. Delivery Fee Revenue | 339,725 | 11.58 | 2,165,745 | 15.00 |
| **6. Net Revenue** | **3,336,582** | **113.71** | **20,067,265** | **138.99** |
| 7. Rider Cost | 1,701,894 | 58.00 | 5,026,270 | 34.81 |
| 8. Packaging Cost (₹7/order) | 205,401 | 7.00 | 1,010,681 | 7.00 |
| *Variable CM (Before Store Cost)* | *+1,429,287* | *+48.71* | *+14,030,314* | *+97.17* |
| 9. Night Store Cost (896 store-nights × ₹2,300) | 2,060,800 | 70.23 | 0 | 0.00 |
| **10. Contribution Margin** | **−631,513** | **−21.52** | **+14,030,314** | **+97.17** |

### Store-Night Cost Allocation & Zero-Order Nights
We construct the complete Cartesian product `store_night_grid = 16 night-enabled stores × 56 post-launch nights = 896 store-nights` (`₹2,060,800`). While all 896 store-nights in v1.1 recorded between 10 and 66 delivered orders (`zero-order store-nights = 0`), every aggregate query sums `store_night_grid.night_store_cost` directly before per-order division so zero-order nights are never dropped under any slice.

### City & Hour-Band Dispersion
- **City Economics (Night):**
  - **Bengaluru:** 10,070 orders (45.0/store-night) → Store cost ₹51.16/ord → **−₹1.77/order** (**+₹10.67/ord in Control!**)
  - **Mumbai:** 8,973 orders (40.1/store-night) → Store cost ₹57.42/ord → **−₹9.41/order** (**+₹4.52/ord in Control!**)
  - **Gurugram:** 5,239 orders (23.4/store-night) → Store cost ₹98.34/ord → **−₹50.65/order** (−₹265.4k total)
  - **Hyderabad:** 5,061 orders (22.6/store-night) → Store cost ₹101.80/ord → **−₹52.14/order** (−₹263.9k total)
- **Hourly Economics (Night, equal-hour ₹575/store-hour split):**
  - `00:00–01:00` (12,281 orders, 41.9%): **+₹6.90/order** (Profitable)
  - `01:00–02:00` (8,796 orders, 30.0%): **−₹10.38/order**
  - `02:00–03:00` (5,303 orders, 18.1%): **−₹48.22/order**
  - `03:00–04:00` (2,963 orders, 10.1%): **−₹124.64/order**

---

## 5. Free-Delivery Experiment Readout

### A. Randomization & Covariate Balance (N = 42,000 Customer-Level Assignment)
- **Sample Ratio (50/50):** 21,098 Free Delivery (50.23%) vs 20,902 Control (49.77%), Exact Binomial `p = 0.341` → **Balanced**.
- **City Distribution:** χ² = 2.406, `p = 0.493` → **Balanced**.
- **Pre-Launch Orders (W1–W8):** 3.4076 vs 3.4141 (`t = −0.220, p = 0.826, |SMD| = 0.002`) → **Balanced**.
- **Pre-Launch GMV (W1–W8):** ₹1,961.78 vs ₹1,972.91 (`t = −0.622, p = 0.534, |SMD| = 0.006`) → **Balanced**.
- **Account Tenure:** 253.6 d vs 256.6 d (`p = 0.0088`, `|SMD| = 0.026`) → Statistically significant only due to huge N; practically negligible (`|SMD| < 0.05`).

### B. Customer-Level Outcomes (Respecting Customer-Level Randomization)
| Metric | Free Delivery | Control | Diff [95% CI] | Rel Lift | Test & p-value |
|---|---:|---:|---|---:|---|
| Night Conversion (All 42k Users) | 21.53% | 21.18% | +0.35 pp [−0.43, +1.14] | +1.67% | Z-test `p = 0.377` (NS) |
| **Night Orders / Assigned User (Q12)** | **0.7467** | **0.6501** | **+0.0966 [+0.067, +0.126]** | **+14.85%** | Welch `p = 1.66e-10` |
| Night Repeat Rate (Converters) | 88.11% | 83.26% | +4.85 pp [+3.41, +6.30] | +5.83% | Z-test `p = 5.15e-11` |
| Night AOV (Customer-Level Mean) | ₹473.89 | ₹474.34 | −₹0.45 [−₹6.45, +₹5.56] | −0.09% | Welch `p = 0.884` (NS) |
| **Variable CM / User (Pre-Store)** | **₹27.82** | **₹40.30** | **−₹12.48 [−₹14.16, −₹10.80]** | **−30.96%** | Welch `p = 5.50e-48` |
| Total CM / User (Incl. Store Cost) | −₹24.58 | −₹5.41 | −₹19.17 [−₹20.50, −₹17.84] | −354.6% | Welch `p = 4.88e-174` |
| Daytime Orders / User (Spillover) | 3.4539 | 3.4213 | +0.0326 [−0.026, +0.091] | +0.95% | Welch `p = 0.275` (NS) |

### C. Novelty Effect Decay (Weeks 9 → 16)
Weekly relative lift decayed linearly at **−4.26 percentage points per week** (`R² = 0.814`, `p = 0.00215`):
- **W09:** +36.57% (`p = 5.6e-17`) → **W10:** +27.19% (`p = 1.3e-10`) → **W11:** +12.05% → **W12:** +14.42% → **W13:** +10.19% → **W14:** +12.51% → **W15:** +7.47% (`p = 0.062`, NS) → **W16:** **−0.03%** (`p = 0.994`, completely vanished).

**Conclusion:** Classic **novelty spike with zero sustained lift**. Rolling out Free Delivery permanently sacrifices ₹25/order for zero incremental steady-state demand.

---

## 6. Bonus Analyses (Customer Behavior, Forecasting & Scenarios)

- **Bonus A — Night-to-Day Behavior:** Night users (8,968) place virtually identical daytime orders as non-night users (33,032): **3.439 vs 3.437** post-launch (`p = 0.960`). Difference-in-Differences (Post − Pre daytime orders) is **−0.053 orders** (`p = 0.089`, NS). Because night usage is self-selected, this is descriptive/quasi-experimental; together with the randomized experiment's null daytime spillover (`p = 0.275`), it rules out any daytime halo justification.
- **Bonus B — 4-Week Night Demand Forecast (Weeks 17–20):** Evaluated 4 models on a 14-day holdout (Weeks 15–16). **Damped Holt Exponential Smoothing** achieved **0.33% Weekly MAPE** (2.75% Daily MAPE), outperforming Naive 4-Week Rolling Mean baseline (2.23% Weekly MAPE). Projected Weeks 17–20 total: **14,157 night orders** (95% PI: **13,570 – 14,745**; ~3,539/week).
- **Bonus C — Scenario Simulator:**
  - *Pricing Only (₹25 fee, −7% vol normalization, 16 stores):* CM improves +₹266k to −₹365k (Bengaluru +₹71.5k, Mumbai breakeven).
  - *CFO Recommended (₹25 fee, −7% vol, 4/4/2/2 hubs @ 80% retention):* CM flips by **+₹722k** to **+₹90,504 (+₹3.44/order)** across 26,331 orders.
  - *Operating Window Cut (00:00–02:00 + ₹25 fee, hourly-scaled store cost):* CM flips by **+₹818k** to **+₹186,217 (+₹9.50/order)** across 19,602 orders.
  - *Stress Test (Rider +20%, status quo):* 8-week losses deepen by −₹340k to **−₹971,892 (−₹33.12/order)**.

---

## 7. Dashboard Architecture

**QuettaBIT** is built entirely in modular Python + Streamlit + DuckDB + Plotly across 8 pages:
1. **Executive Overview:** CFO command center, KPI cards, 3 auto-computed findings, 4 core diagnostic charts.
2. **Profitability Intelligence:** 10-step P&L waterfall, city/hour/week/experiment views, dark-store drill-down.
3. **Customer Intelligence:** Repeat rates, channel segments, cohort heatmap, Bonus A DiD analysis.
4. **Experiment Lab:** SRM & covariate balance, customer-level statistical readout, weekly novelty decay chart.
5. **Data Quality & Audit:** Raw-to-clean waterfall, UTC→IST clock distortion chart, 6-hour refund trap, 12/12 validation table.
6. **12 Business Questions:** Exportable summary ledger + expandable live DuckDB SQL & result tables.
7. **Forecast & Scenario Lab:** 4-week Holt forecast with prediction bands + interactive What-If policy simulator.
8. **AI Business Analyst:** Controlled Gemini 2.5 Flash synthesis over vetted Python/DuckDB tools with automatic deterministic fallback.

---

## 8. AI Reliability & Judgment

QuettaBIT enforces the principle: **Gemini interprets · Python verifies · ML discovers · SQL retrieves.**
- **Where AI Helped:** Accelerating modular boilerplate, drafting Plotly themes, structuring SQL queries, and synthesizing executive narratives strictly from verified JSON tool outputs.
- **How Outputs Were Verified:** Automated test suite (`tests/test_analytics.py`) asserts 100% numeric parity between DuckDB SQL queries and independent Pandas aggregations across all 12 questions, reconciles every P&L slice to exact ₹2,060,800.00 night store liability, and verifies 12 business-rule assertions.
- **Real Analytical Mistakes Caught & Corrected During Development:**
  1. **Exact-Row Duplicate Under-Counting (1,133 vs 3,702):** Early inspection checking `orders.duplicated()` detected only **1,133** exact string duplicates and missed **2,569 cross-system duplicates** where the same `order_id` was logged once in `app` (IST, lowercase city) and once in `legacy_pos` (UTC `'Z'`, capitalized city). Grouping by `order_id` and verifying 100% column equality *after* IST & city normalisation corrected the duplicate count to **3,702** (3,685 non-test).
  2. **The 57th-Night Store-Cost Trap (`2026-11-23` Refund Timestamps):** Checking `max(created_at_ist)` across all rows returned `2026-11-23 05:03:47`, which initially risked generating a 57-night calendar grid (overstating night store costs by `16 × ₹2,300 = ₹36,800`). Inspecting those 36 rows revealed 100% were `REFUNDED` rows lagged exactly 360 minutes from Nov 22 evening orders—confirming the true post-launch delivery window is exactly **56 nights (8 weeks)** and exposing the broader 6-hour refund timestamp trap.

---

## 9. Methodology & Limitations

- **Cost Sheet Adherence:** Contribution margin strictly follows `cost_sheet.json` (`Net revenue = 22% × (GMV − discount) + delivery fee`). Refunded GMV is reported separately; deducting 22% gross margin on refunded GMV would reduce Night CM/order by an additional ₹2.84 (to −₹24.36/order).
- **Forecast Horizon:** Only 8 post-launch weeks exist, precluding annual/holiday seasonality estimation; intervals reflect residual variance rather than structural policy shifts.
- **Scenario Elasticity:** What-if projections assume constant AOV and explicit user-configurable demand elasticity/hub retention parameters and are always labelled as hypothetical projections.
