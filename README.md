# QuettaBIT — AI-Powered Business Intelligence & Decision Support Platform

> **"Every bit of data. A bigger picture."**

QuettaBIT is a production-grade, modular Business Intelligence and decision-support platform built in **Python, Streamlit, DuckDB, Plotly, SciPy, Statsmodels, Scikit-learn, and Google Gemini**.  
In this competition deployment, QuettaBIT analyses **Zippto**, a 10-minute grocery delivery business, evaluating its **Night Owl (00:00–04:00 IST)** expansion and **Free-Delivery A/B Experiment** across 16 weeks (~340k raw order rows).

---

## Competition Submission Deliverables

| Deliverable | Public Link |
|---|---|
| **Live Interactive Dashboard (Streamlit Cloud)** | [https://quettabit.streamlit.app](https://quettabit.streamlit.app) |
| **Final Competition Report (18-Page PDF)** | [reports/Zippto_Night_Owl_Competition_Report.pdf](https://github.com/011-Alan/QuettaBIT/blob/main/reports/Zippto_Night_Owl_Competition_Report.pdf) |
| **Standalone One-Page CFO Decision Memo** | [reports/cfo_memo.md](https://github.com/011-Alan/QuettaBIT/blob/main/reports/cfo_memo.md) |
| **Reproducible DuckDB SQL Queries (Q01–Q12)** | [sql/business_queries.sql](https://github.com/011-Alan/QuettaBIT/blob/main/sql/business_queries.sql) |
| **Public GitHub Repository** | [https://github.com/011-Alan/QuettaBIT](https://github.com/011-Alan/QuettaBIT) |

---

## Key Analytical Highlights (Verified on Zippto Night Owl v1.1)

- **Data Hygiene:** Reproducible cleaning pipeline transforms **340,249 raw rows** into **316,981 delivered orders** — fixing **102,224 UTC timestamps**, **102,359 city spelling variants**, **3,702 duplicate rows** (incl. 2,569 cross-system `app`/`legacy_pos` dupes), **900 unique QA test orders**, and **10,005 linked refund rows** (resolving a hidden 360-minute refund lag).
- **Unit Economics:** Daytime orders earn **+₹97.17/order** (+₹14.03M total), while Night orders lose **−₹21.52/order** (−₹631.5k total) despite **+₹48.71/order** positive variable margin — driven by ₹2,060,800 in fixed night store overhead (896 store-nights × ₹2,300) and waived ₹25 delivery fees.
- **City Dispersion:** **Hyderabad (−₹52.14/order)** and **Gurugram (−₹50.65/order)** drive 83.8% of night losses due to half the store-night density (~23 vs 40–45 orders/store-night) of **Bengaluru (−₹1.77/order)** and **Mumbai (−₹9.41/order)** — both of which are already profitable in the Control arm (+₹10.67 and +₹4.52/order).
- **Experiment Novelty Decay:** Free delivery lifted cumulative night orders/user by **+14.85%** (`0.7467` vs `0.6501`, `p = 1.66e-10`), but weekly lift collapsed from **+36.57% in Week 9 to −0.03% in Week 16** (slope −4.26 pp/week, `p = 0.002`) while destroying **−₹12.48/assigned user** in variable margin.
- **Strategic Decision:** Do **not** shut down Night Owl. Immediately terminate Free Delivery (reinstate ₹25 fee), keep 4 night stores in Bengaluru & Mumbai, and consolidate Hyderabad & Gurugram from 4 → 2 night hubs (or trim 02:00–04:00 IST), flipping 8-week night contribution margin from **−₹631.5k** to **+₹90.5k–₹186.2k**.

---

## Architecture

```
QuettaBIT/
├── app.py                              # Enterprise navigation shell & cached DuckDB bootstrap
├── views/                              # Multipage views (routed via st.navigation in app.py)
│   ├── 01_Executive_Overview.py        # CFO Command Center, KPIs, 3 automated findings
│   ├── 02_Profitability.py             # 10-step P&L waterfall, city/hour/store drill-down
│   ├── 03_Customer_Intelligence.py     # Repeat cohorts & Bonus A (Night-to-Day DiD)
│   ├── 04_Experiment_Lab.py            # SRM/balance, customer-level stats, novelty decay
│   ├── 05_Data_Quality.py              # 5 planted issues, UTC/refund diagnostics, 12/12 checks
│   ├── 06_Business_Questions.py        # All 12 competition Q&As with live DuckDB SQL
│   ├── 07_Forecast_and_Simulator.py    # Bonus B (4W Holt forecast) + Bonus C (What-If engine)
│   └── 08_AI_Analyst.py                # Gemini + verified Python/DuckDB analyst (with fallback)
├── src/
│   ├── config.py                       # Competition definitions, canonical mappings, theme tokens
│   ├── data_loader.py                  # Auto-downloads official Zippto archive if absent
│   ├── data_cleaning.py                # Reproducible pipeline + DataQualityAudit trail
│   ├── validation.py                   # 12 automated business-rule validation assertions
│   ├── database.py                     # In-memory DuckDB analytical engine (read-only SQL guard)
│   ├── metrics.py                      # Live DuckDB queries for all 12 mandatory questions
│   ├── unit_economics.py               # Full P&L build-up & complete store-night cost grid
│   ├── experiment_analysis.py          # Customer-level Welch t / z / Mann-Whitney / novelty decay
│   ├── customer_analysis.py            # Repeat rates, cohorts, Bonus A DiD behavior analysis
│   ├── forecasting.py                  # 4-week night demand forecast & 4-model backtest
│   ├── scenario_analysis.py            # Interactive what-if unit economics simulator
│   ├── ai_engine.py                    # Controlled Gemini + Python/DuckDB tool-calling engine
│   └── ui_components.py                # Pure-black (#000000) workstation CSS, KPI cards, Plotly theme helper
├── sql/business_queries.sql            # Standalone reproducible DuckDB SQL script
├── reports/
│   ├── Zippto_Night_Owl_Competition_Report.pdf  # Final 18-page publication-ready competition report PDF
│   ├── cfo_memo.md                              # One-page executive CFO decision memo
│   └── competition_report.md                    # Markdown analytical & AI-judgment report source
├── tests/test_analytics.py             # Automated SQL == Pandas & unit-economics test suite
├── .streamlit/config.toml              # Pure-black (#000000) enterprise workstation theme
├── requirements.txt
└── README.md
```

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Application & UI | Python 3.11, Streamlit (multipage `st.navigation`, custom enterprise CSS) |
| Data & Analytical SQL | Pandas, NumPy, DuckDB (in-memory analytical SQL) |
| Visualization | Plotly (interactive pure-black `#000000` themed charts) |
| Statistics & Forecasting | SciPy, Statsmodels (Holt Exponential Smoothing), Scikit-learn (Ridge) |
| AI Decision Assistant | Google Gemini API (`google-genai`) + Verified Deterministic Engine fallback |

---

## Running Locally

```bash
git clone <your-repo-url>
cd QuettaBIT
pip install -r requirements.txt

# Optional: verify all 12 questions, SQL==Pandas parity, and unit economics
python tests/test_analytics.py

# Launch QuettaBIT
streamlit run app.py
```

The first startup automatically downloads the official Zippto Night Owl v1.1 archive into `data/raw/` if not already present locally, runs the reproducible cleaning pipeline, validates all 12 assertions, and caches the analytical DuckDB engine in memory.

### Optional Gemini API Configuration
The entire BI platform and AI Business Analyst work out-of-the-box without an API key (via QuettaBIT's **Verified Deterministic Engine**). To enable natural-language synthesis via Google Gemini, set `GEMINI_API_KEY` either as an environment variable or in `.streamlit/secrets.toml` (never commit secrets to Git):

```toml
# .streamlit/secrets.toml (local only — excluded by .gitignore)
GEMINI_API_KEY = "your-gemini-api-key"
```

---

## Dual-Mode Architecture (Zippto Competition Default + Universal BI)

QuettaBIT opens directly into **Zippto Competition** mode and offers a secondary **Universal BI** mode from the sidebar (loaded lazily only when selected):
- **Mode 1 · Zippto Competition (Default) (`src/*.py`, `views/01–08`):** 100% preserved Zippto Night Owl analytical engine, DuckDB SQL queries, 12 verified business questions, Experiment Lab, CFO Memo, and competition report.
- **Mode 2 · Universal BI (`src/universal/`, `views/u01–u08`):** Multi-file ingestion (CSV, multi-sheet XLSX/XLS, JSON, Parquet, ZIP with path-traversal protection), 13-stage Explainable Data Processing Journey, Multi-Dataset Relationship Discovery & Join Validator, paginated Data Studio with Undo/Restore, approval-gated NL editing, batched spreadsheet `=AI(...)` formulas, schema-adaptive Executive Dashboard with inline **Ask AI about this**, Decision Comparison & Priority Ranker, What-If Simulator, Time-Series Forecasting & Anomaly Detection, Report Exporter, and Performance Telemetry.

---

## Deploying to Streamlit Community Cloud

1. Push this repository to a public GitHub repository (raw CSVs and `.streamlit/secrets.toml` are automatically ignored via `.gitignore`).
2. Visit [share.streamlit.io](https://share.streamlit.io) → **New app** → select your repository, branch (`main`), and main file path `app.py`.
3. *(Optional)* Add `GEMINI_API_KEY` under **App Settings → Secrets**.
4. Click **Deploy**. On first boot, `src/data_loader.py` downloads and caches the official dataset archive automatically with zero local dependencies.

---

## AI Reliability Guardrails & Limitations

- **Gemini interprets · Python verifies · ML discovers · SQL retrieves.**
- The AI Analyst **never** executes free-form generated SQL and **never** invents metrics; every numerical figure originates from vetted Python/DuckDB functions and is presented alongside explicit *Verified Finding*, *Statistical Finding*, *Hypothesis*, *Recommendation*, and *Limitation* badges.
- See [reports/competition_report.md](reports/competition_report.md) and [reports/cfo_memo.md](reports/cfo_memo.md) for complete methodology, SQL parity verification, real AI mistakes caught during development, and analytical limitations.
