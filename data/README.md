# Zippto Night Owl Dataset (v1.1)

## Provenance
- **Source Archive**: `https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip`
- **Track**: India AI Open, Round 2 — Data Analyst (Build)
- **Coverage**: 16 weeks (`2026-08-03` to `2026-11-22` IST), 4 Indian cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`), 28 dark stores (16 night-enabled), 42,000 customers, 240 riders, and 340,249 raw order rows.

## Files Included in Archive
| File | Description |
|---|---|
| `orders.csv` | 340,249 raw rows across 16 weeks (DELIVERED, CANCELLED, REFUNDED), with planted duplicates, city spelling variants, mixed UTC/IST timestamps, negative refund rows, and QA test orders. |
| `customers.csv` | 42,000 customer records (`customer_id`, `city`, `signup_date`). |
| `stores.csv` | 28 stores across 4 cities (`store_id`, `city`, `night_enabled`). 4 night-enabled stores per city (16 total). |
| `riders.csv` | 240 delivery riders (`rider_id`, `city`). |
| `experiment_assignment.csv` | 42,000 customer-level experiment assignments (`free_delivery` vs `control`, assigned `2026-09-28`). |
| `cost_sheet.json` | Financial unit-economics parameters (22% gross margin on goods, ₹7 packaging/order, ₹2,300 night store cost per night-enabled store per night). |
| `cost_rider_by_hour.csv` | Hourly rider delivery cost per order (₹58 for 00:00–03:59, ₹42 for 04:00–05:59 & 22:00–23:59, ₹34 for 06:00–21:59). |
| `questions.md` | Competition definitions and the 12 mandatory business questions. |

## Automatic Loading
Raw CSV files are excluded from Git to keep the repository lightweight. At startup, `src/data_loader.py` automatically detects whether `data/raw/extracted/` is present locally and, if not, downloads and extracts the official archive into a local cache before running the reproducible cleaning pipeline.
