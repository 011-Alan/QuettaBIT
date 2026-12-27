# QuettaBIT — Quetta Business Intelligence Tool

> **"Every bit of data. A bigger picture."**

**QuettaBIT** (**Quetta Business Intelligence Tool**) is a production-grade, AI-assisted Business Intelligence and Decision Support platform built in **Python, Streamlit, DuckDB, Plotly, SciPy, Statsmodels, Scikit-learn, and Google Gemini**.

Designed with a **pure-black (`#000000`) enterprise workstation aesthetic** and a **dual-mode architecture**, QuettaBIT opens directly into the **Zippto Night Owl** competition workspace (answering *"Are late-night orders making or losing money?"* across 16 weeks and ~340k raw order rows) while also providing a full **Universal BI** mode for analysing arbitrary multi-file business datasets.

---

## Competition Submission Deliverables

| Deliverable | Public Link |
|---|---|
| **Live Interactive Dashboard (Streamlit Cloud)** | [https://quettabit.streamlit.app](https://quettabit.streamlit.app) |
| **Final Competition Report (18-Page PDF)** | [reports/Zippto_Night_Owl_Competition_Report.pdf](https://github.com/011-Alan/QuettaBIT/blob/main/reports/Zippto_Night_Owl_Competition_Report.pdf) |
| **Standalone One-Page CFO Decision Memo** | [reports/cfo_memo.md](https://github.com/011-Alan/QuettaBIT/blob/main/reports/cfo_memo.md) |
| **Full Markdown Analytical Report** | [reports/competition_report.md](https://github.com/011-Alan/QuettaBIT/blob/main/reports/competition_report.md) |
| **Reproducible DuckDB SQL Queries (Q01–Q12)** | [sql/business_queries.sql](https://github.com/011-Alan/QuettaBIT/blob/main/sql/business_queries.sql) |
| **Public GitHub Repository** | [https://github.com/011-Alan/QuettaBIT](https://github.com/011-Alan/QuettaBIT) |

---

## Executive Summary — Zippto Night Owl Verdict

On **28 September 2026 (Week 9)**, **Zippto** (a 10-minute grocery delivery app) launched **Night Owl** (`00:00–04:00 IST` delivery across 16 night-enabled dark stores in **Bengaluru, Mumbai, Gurugram, and Hyderabad**) alongside a customer-level **Free-Delivery A/B Experiment** waiving the ₹25 night delivery fee for half of its 42,000 registered users.

### Central Verdict
**Do NOT shut down Night Owl. Restructure immediately:**
1. **Terminate the Free-Delivery promotion immediately** and reinstate the ₹25 night delivery fee across 100% of users.
2. **Retain 4 night-enabled stores in Bengaluru and Mumbai**, where Control-arm orders are already contribution-positive (**+₹10.67/order** and **+₹4.52/order**).
3. **Consolidate Hyderabad and Gurugram from 4 to 2 night hub stores each** (and pilot an `00:00–02:00 IST` cutoff in low-density zones), flipping 8-week night contribution margin from **−₹631,513 (−₹21.52/order)** to an estimated **+₹90,504 to +₹186,217 (+₹3.44 to +₹9.50/order)**.

---

## Verified Competition Results (M1–M7 + Bonus A–D)

### M1 · Data Quality & Cleaning Audit (`340,249 → 316,981` Delivered Orders)
All raw files are preserved untouched; cleaning executes deterministically in `src/data_cleaning.py` and passes **12/12 automated business-rule assertions** (`src/validation.py`):

| # | Planted Issue | Rows Affected | Cleaning Action & Reason |
|---|---|---:|---|
| 1 | **Mixed UTC & IST Timestamps** | **102,224** (30.04%) | Trailing ISO-8601 `'Z'` (`legacy_pos`) converted `+05:30` to `Asia/Kolkata` IST *before* `00:00–03:59` Night vs `04:00–23:59` Day classification. |
| 2 | **Inconsistent City Spellings** | **102,359** (30.08%) | 13 raw city variants normalized to 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) with 0 store-city mismatches. |
| 3 | **Duplicate Order Rows** | **3,702** (`3,685` non-test) | Deduplicated on `order_id` *after* IST & city fix (catching 1,133 exact raw dupes + 2,569 cross-system `app`/`legacy_pos` dupes). |
| 4 | **QA Test Orders** | **900** unique (`917` raw) | Excluded `is_test == True` (`C_TEST_QA`, `T*` IDs, ₹1.00 GMV). |
| 5 | **Negative Refunds & Cancellations** | **10,005** ref. / **8,661** canc. | Separated from `DELIVERED`; linked 100% (`10,005/10,005`) of refunds to original `order_id`, resolving a **360-minute (6-hour) refund timestamp lag** where 100% of night refunds were logged during daytime. |

### M2 · Unit Economics & Profitability (Since Launch: Weeks 9–16)
Strictly following `cost_sheet.json` (`Net Revenue = 22% × (GMV − Discount) + Delivery Fee`; `₹7` packaging; hourly rider cost `₹58` night / `₹34–₹42` day; `₹2,300` per night-enabled store-night across all **896 store-nights = ₹2,060,800**, including zero-order store-nights):

| Metric | Night (`00:00–03:59 IST`) | Day (`04:00–23:59 IST`) |
|---|---:|---:|
| **Delivered Orders** | **29,343** (16.89%) | **144,383** (83.11%) |
| **Average Order Value (GMV)** | ₹475.08 | ₹575.30 |
| **Net Revenue / Order** | ₹113.71 | ₹138.99 |
| **Variable CM / Order (Pre-Store)** | **+₹48.71** (+₹1.43M total) | **+₹97.17** (+₹14.03M total) |
| **Night Store Cost / Order** | −₹70.23 (₹2,060,800 total) | ₹0.00 |
| **Net Contribution Margin / Order** | **−₹21.52** (−₹631,513 total) | **+₹97.17** (+₹14,030,314 total) |

- **City Dispersion (Night):** **Hyderabad (−₹52.14/ord)** and **Gurugram (−₹50.65/ord)** drive **83.8% of total night losses** (~23 orders/store-night), whereas **Bengaluru (−₹1.77/ord; +₹10.67 Control)** and **Mumbai (−₹9.41/ord; +₹4.52 Control)** average 40–45 orders/store-night.
- **Hour-Band Dispersion (Equal-Hour Split):** `00:00–01:00` is profitable (**+₹6.90/ord**), while `02:00–03:00` (**−₹48.22/ord**) and `03:00–04:00` (**−₹124.64/ord**) carry only 28.2% of night volume.

### M3 · All 12 Mandatory Business Questions (100% DuckDB SQL == Pandas Parity)

| Q# | Question | Verified Answer |
|---|---|---|
| **Q01** | Delivered orders after cleaning (all 16 weeks)? | **316,981 delivered orders** |
| **Q02** | Net GMV (GMV − refunds) by city since launch, ranked? | **#1 Bengaluru ₹32.12M** · **#2 Mumbai ₹29.16M** · **#3 Gurugram ₹17.02M** · **#4 Hyderabad ₹16.82M** |
| **Q03** | Share of orders since launch that are night orders? | **16.89%** (`29,343 / 173,726`) |
| **Q04** | Average Order Value (GMV) for night and day since launch? | **Night: ₹475.08** \| **Day: ₹575.30** |
| **Q05** | On-time delivery % for night and day since launch? | **Night: 80.31%** (15m SLA) \| **Day: 66.58%** (10m SLA) |
| **Q06** | Contribution margin per order (night and day, incl. store cost)? | **Night: −₹21.52/order** \| **Day: +₹97.17/order** |
| **Q07** | City with the most negative night CM per order? | **Hyderabad (−₹52.14/order)** |
| **Q08** | Night repeat rate (≥ 2 night orders among night buyers)? | **85.72%** (`7,687 / 8,968`) |
| **Q09** | Refund rate (refunded GMV / GMV) for night and day? | **Night: 2.72%** \| **Day: 1.81%** |
| **Q10** | Duplicate order rows removed? | **3,702** (`3,685` excluding 17 QA test duplicates) |
| **Q11** | Raw rows with timestamps in UTC? | **102,224 raw rows** (`30.04%`) |
| **Q12** | Experiment night orders/assigned user & % lift? | **FD: 0.7467** \| **Control: 0.6501** \| **Lift: +14.85%** |

### M4 · Free-Delivery Experiment Readout (`N = 42,000` Customer-Level Assignment)
- **Randomisation:** Balanced across 50/50 split (`21,098` vs `20,902`, `p = 0.341`), cities (`p = 0.493`), pre-launch orders (`p = 0.826`), and pre-launch GMV (`p = 0.534`).
- **Treatment Effects:** Cumulative night orders/user rose **+14.85%** (`p = 1.66e-10`), but night conversion lift was null (**+0.35 pp**, `p = 0.377`), AOV was unchanged (`p = 0.884`), daytime spillover was null (`p = 0.275`), and **variable CM/assigned user dropped −₹12.48** (`p = 5.5e-48`, ~₹263k destroyed).
- **Novelty Decay:** Weekly lift collapsed linearly at **−4.26 pp/week** (`R² = 0.814`, `p = 0.002`) from **+36.57% (W09)** down to **−0.03% (W16, `p = 0.994`)**.

### Bonus A–D
- **Bonus A (Night-User Daytime Behaviour):** Welch t-test & Difference-in-Differences show **no daytime halo and no cannibalization** (post-launch `3.439` vs `3.437`, `p = 0.960`; DiD `−0.053` orders, `p = 0.089` NS).
- **Bonus B (4-Week Night Demand Forecast):** **Damped Holt Exponential Smoothing** beats Naive 4-Week Rolling Mean (`0.33%` vs `2.23%` holdout weekly MAPE), projecting **14,157 night orders** for Weeks 17–20 (`95% PI: 13,570 – 14,745`).
- **Bonus C (Ask-the-Data AI Analyst):** Controlled **Google Gemini Function Calling** over 11 whitelisted Python/DuckDB tools with parameter validation, dynamic model discovery, concise **Finding / Reason / Impact / Action** responses, honest connection status badges, and automatic **Verified Deterministic Engine** fallback.
- **Bonus D (Business Scenario Simulator):** Deterministic What-If policy engine modelling delivery fees, rider cost inflation, store cost reductions, operating-hour cuts, and hub consolidation (explicitly labelled as hypothetical projections).

---

## Dual-Mode Platform Architecture

QuettaBIT opens directly into **Zippto Competition** mode and offers a secondary **Universal BI** mode from the sidebar (lazy-loaded only when selected):

- **Mode 1 · Zippto Competition (Default):** 8 interactive analytical pages (`views/01_Executive_Overview.py` through `views/08_AI_Analyst.py`) powered by `src/*.py`, Parquet disk caching, `@st.cache_data`, `@st.fragment`, and thread-safe in-memory DuckDB.
- **Mode 2 · Universal BI (`src/universal/`, `views/u01–u08`):** Multi-file ingestion (CSV, multi-sheet XLSX/XLS, JSON, Parquet, ZIP with path-traversal protection), 13-stage Explainable Data Processing Journey, Multi-Dataset Relationship Discovery & Join Validator, paginated Data Studio with Undo/Restore, approval-gated NL editing, batched spreadsheet `=AI(...)` formulas, schema-adaptive Executive Dashboard with inline **Ask AI about this**, Decision Comparison & Priority Ranker, What-If Simulator, Time-Series Forecasting & Anomaly Detection, Report Exporter, and Performance Telemetry.

```text
QuettaBIT/
├── app.py                                      # Pure-black navigation shell & cached DuckDB bootstrap
├── views/
│   ├── 01_Executive_Overview.py                # CFO Command Center, 7 KPIs, 3 findings, full-filter charts
│   ├── 02_Profitability.py                     # 10-step P&L waterfall, city/hour/week & dark-store drill-down
│   ├── 03_Customer_Intelligence.py             # Repeat rates, cohorts & Bonus A (Night-to-Day DiD)
│   ├── 04_Experiment_Lab.py                    # SRM/balance, customer-level stats & novelty decay
│   ├── 05_Data_Quality.py                      # 5 planted issues, UTC/refund diagnostics, 12/12 checks
│   ├── 06_Business_Questions.py                # Compact 4-column Q01–Q12 ledger + expandable SQL & CSV export
│   ├── 07_Forecast_and_Simulator.py            # Bonus B (4W Holt forecast) + Bonus C/D (What-If simulator)
│   ├── 08_AI_Analyst.py                        # Gemini Function Calling + Verified Deterministic Engine
│   └── u01_Home.py ... u08_Reports_Settings.py # Secondary Universal BI workspace (lazy-loaded)
├── src/
│   ├── config.py                               # Competition definitions (Night 00–04 / Day 04–24 IST), palette
│   ├── data_loader.py                          # Auto-downloads official Zippto archive if absent
│   ├── data_cleaning.py                        # Reproducible pipeline + DataQualityAudit trail
│   ├── cache_store.py                          # Parquet warm-cache layer (~279 ms load, 60.2 MB RAM)
│   ├── validation.py                           # 12 automated business-rule validation assertions
│   ├── database.py                             # Thread-safe in-memory DuckDB engine (read-only SQL guard)
│   ├── metrics.py                              # Live DuckDB queries for all 12 mandatory questions
│   ├── unit_economics.py                       # Vectorized P&L build-up & complete store-night grid
│   ├── experiment_analysis.py                  # Customer-level Welch t / z / Mann-Whitney / novelty decay
│   ├── customer_analysis.py                    # Repeat rates, cohorts, Bonus A DiD behavior analysis
│   ├── forecasting.py                          # 4-week night demand forecast & 4-model backtest
│   ├── scenario_analysis.py                    # Interactive what-if unit economics simulator
│   ├── ai_engine.py                            # Gemini Function Calling (11 vetted tools) + fallback
│   ├── cached_queries.py                       # @st.cache_data analytical query layer
│   ├── ui_components.py                        # Pure-black (#000000) workstation CSS, KPI cards, Plotly theme
│   └── universal/                              # Universal BI engine (profiler, studio, dashboard_gen, etc.)
├── sql/business_queries.sql                    # Standalone reproducible DuckDB SQL script (Q01–Q12)
├── reports/
│   ├── Zippto_Night_Owl_Competition_Report.pdf # Final 18-page publication-ready competition report PDF
│   ├── cfo_memo.md                             # One-page executive CFO decision memo (M6)
│   └── competition_report.md                   # Markdown analytical & AI-judgment report source
├── tests/
│   ├── test_analytics.py                       # Automated M1–M7, SQL==Pandas, zero-order & AI edge-case suite
│   └── test_universal_bi.py                    # Universal BI ingestion, studio, security & scaling suite
├── .streamlit/config.toml                      # Pure-black (#000000) enterprise workstation theme
├── requirements.txt
└── README.md
```

---

## Technology Stack & Measured Performance

| Layer | Technologies |
|---|---|
| **Application & UI** | Python 3.11, Streamlit (`st.navigation`, `st.fragment`, `st.cache_data`, pure-black `#000000` CSS) |
| **Data & Analytical SQL** | Pandas, NumPy, PyArrow (Parquet), DuckDB (in-memory analytical SQL) |
| **Visualisation & Reporting** | Plotly (interactive pure-black `#000000` charts), Matplotlib (300-DPI print charts), ReportLab Platypus (PDF) |
| **Statistics & Forecasting** | SciPy (Welch t, Z-test, Mann-Whitney U, Chi-squared, Exact Binomial), Statsmodels (Damped Holt), Scikit-learn |
| **AI Decision Assistant** | Google Gemini API (`google-genai` native Function Calling) + Verified Deterministic Engine fallback |

**Measured Benchmarks:** Warm Parquet load **279.3 ms** · Delivered DataFrame RAM **60.2 MB** · DuckDB init **367.5 ms** · All 12 SQL queries **1,014.5 ms** · AI Analyst deterministic response **143–289 ms** · Universal BI 50,000-row journey + dashboard **523.8 ms**.

---

## Running Locally & Running Tests

```bash
git clone https://github.com/011-Alan/QuettaBIT.git
cd QuettaBIT
pip install -r requirements.txt

# Run the complete competition verification & regression suite
python tests/test_analytics.py

# Run the Universal BI test & scaling suite
python tests/test_universal_bi.py

# Launch QuettaBIT locally
streamlit run app.py
```

On first startup, `src/data_loader.py` automatically downloads and extracts the official Zippto Night Owl v1.1 archive into `data/raw/`, runs the reproducible cleaning pipeline, validates all 12 assertions, and caches the processed Parquet tables locally.

### Optional Gemini API Configuration
The entire BI platform and AI Business Analyst work out-of-the-box without an API key via QuettaBIT's **Verified Deterministic Engine**. To enable Google Gemini synthesis, configure `GEMINI_API_KEY` via Streamlit Secrets (recommended) or an environment variable—never commit keys to Git:

```toml
# .streamlit/secrets.toml (local only — excluded by .gitignore)
GEMINI_API_KEY = "your-gemini-api-key"
```

---

## Deploying to Streamlit Community Cloud

1. Fork or push this repository to a public GitHub repository (raw CSVs and `.streamlit/secrets.toml` are automatically ignored via `.gitignore`).
2. Visit [share.streamlit.io](https://share.streamlit.io) → **New app** → select `011-Alan/QuettaBIT`, branch `main`, and main file path `app.py`.
3. *(Optional)* Add `GEMINI_API_KEY` under **App Settings → Secrets**.
4. Click **Deploy**. The live app opens publicly with zero login required.

---

## AI Reliability Guardrails & Limitations

- **Gemini interprets · Python verifies · ML discovers · SQL retrieves.**
- The AI Analyst **never** executes unrestricted SQL or arbitrary code and **never** invents metrics; every numerical figure originates from vetted Python/DuckDB functions.
- Genuine development mistakes caught and corrected (including exact-row vs cross-system duplicate under-counting `1,133 → 3,702`, the 57th-night `2026-11-23` refund-lag trap `+₹36,800`, and Q12 double-rounding `14.86% → 14.85%`) are documented transparently in [reports/Zippto_Night_Owl_Competition_Report.pdf](https://github.com/011-Alan/QuettaBIT/blob/main/reports/Zippto_Night_Owl_Competition_Report.pdf) (Section 8) and [reports/competition_report.md](https://github.com/011-Alan/QuettaBIT/blob/main/reports/competition_report.md).
