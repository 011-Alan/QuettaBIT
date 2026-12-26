# EXECUTIVE CFO DECISION MEMO

**To:** Chief Financial Officer, Zippto  
**From:** Analytics & Business Intelligence Team (Prepared via **QuettaBIT**)  
**Date:** November 2026 (Post-Week 16 Readout; Data Window: 3 Aug – 22 Nov 2026 IST)  
**Subject:** Strategic Decision on Zippto Night Owl (00:00–04:00 IST) Operations & Free-Delivery Experiment  

---

## 1. Executive Decision

**DO NOT shut down Night Owl. RESTRUCTURE immediately via a 3-lever profitability turnaround:**
1. **Terminate the Night Free-Delivery promotion immediately** and reinstate the ₹25 night delivery fee across 100% of customers.
2. **Maintain 4 night-enabled stores in Bengaluru and Mumbai**, where order density (40–45 orders/store-night) already supports breakeven-to-positive unit economics once the ₹25 fee is restored.
3. **Consolidate Hyderabad and Gurugram from 4 to 2 night hub stores each** (and pilot an **00:00–02:00 IST** cutoff in under-utilized zones), converting Night Owl from an **8-week loss of −₹631,513 (−₹21.52/order)** into an estimated **+₹90,504 to +₹186,217 positive contribution margin** over 8 weeks (**+₹0.72M–₹0.82M** 8-week swing; **+₹4.7M–₹5.3M annualized**).

---

## 2. Three Major Pieces of Analytical Evidence

1. **Variable Unit Economics Are Positive (+₹48.71/order); Fixed Store Under-Utilization Causes the Loss:**
   - Across 29,343 post-launch night orders, Zippto earns **₹113.71** net revenue/order against ₹58.00 rider cost and ₹7.00 packaging = **+₹48.71 variable contribution margin/order** (+₹1.43M before store overhead).
   - Spreading **₹2,060,800** in fixed night store costs (16 night-enabled stores × 56 nights × ₹2,300 = **₹70.23/order**) pushes net margin to **−₹21.52/order** (vs **+₹97.17/order** daytime).
   - **83.8% of total night losses (−₹529,276 of −₹631,513)** come from **Hyderabad (−₹52.14/order)** and **Gurugram (−₹50.65/order)**, which average only **22.6–23.4 orders/store-night** (far below the **37.2 orders/store-night** Control breakeven), whereas **Bengaluru (−₹1.77/order)** and **Mumbai (−₹9.41/order)** are already **positive in the Control arm (+₹10.67/order and +₹4.52/order)**.

2. **Free Delivery Produced Pure Novelty Decay and Destroyed ₹12.48/User in Variable Margin:**
   - Across 42,000 cleanly randomized users (pre-launch orders p = 0.826; GMV p = 0.534), Free Delivery lifted cumulative night orders/user by **+14.85%** (0.7467 vs 0.6501, p = 1.66 × 10⁻¹⁰), but did **not** lift night conversion (+0.35 pp, p = 0.377) or daytime orders (+0.03 orders, p = 0.275).
   - Weekly lift decayed monotonically at **−4.26 pp/week** (R² = 0.81, p = 0.002): from **+36.57%** in Week 9 down to **+7.47%** in Week 15 (not significant, p = 0.062) and **−0.03%** in Week 16 (p = 0.994).
   - Meanwhile, waiving the ₹25 delivery fee reduced variable contribution margin by **−₹12.48 per assigned user** (₹27.82 vs ₹40.30, p = 5.5 × 10⁻⁴⁸) — roughly **₹263k in destroyed variable margin** over 8 weeks.

3. **Night Customers Are Highly Sticky (85.72% Repeat Rate), But Generate Zero Daytime Halo:**
   - Of 8,968 post-launch night buyers, **7,687 (85.72%) placed 2+ night orders** (averaging 3.27 night orders over 8 weeks).
   - However, Difference-in-Differences testing comparing pre-launch (W1–W8) vs post-launch (W9–W16) daytime orders shows **no daytime halo and no cannibalization** (−0.053 orders DiD, p = 0.089; post-launch daytime orders 3.439 vs 3.437). Night Owl cannot be subsidized as a daytime acquisition engine—it must stand on its own unit economics.

---

## 3. Financial, Operational & Customer Implications

| Dimension | Verified Impact & Implication |
|---|---|
| **Financial** | Ending Free Delivery alone (₹25 fee, assuming conservative −7% volume normalization) cuts 8-week losses by **₹266k** and turns Bengaluru profitable (**+₹71.5k, +₹7.63/order**) with Mumbai at breakeven (**−₹0.06/order**). Adding 4→2 hub consolidation in Gurugram & Hyderabad (at 80% demand retention) flips total Night Owl to **+₹90.5k (+₹3.44/order)** across 26,331 orders. Alternatively, trimming 02:00–04:00 IST (if store costs scale hourly) lifts 8-week CM to **+₹186.2k (+₹9.50/order)**. |
| **Operational** | Night on-time delivery (**80.31%** vs 66.58% daytime) is an SLA artifact: night deliveries average **12.51 min** vs **9.12 min** daytime, passing only because the promised SLA was widened from 10 min to 15 min. Moreover, **02:00–04:00 IST** generates only 28.2% of night volume (8,266 orders) and loses **−₹48.22 to −₹124.64/order** on an equal-hour store-cost basis. Night GMV refund rate (**2.72%** vs **1.81%** daytime, +50% higher) signals late-night picking/freshness leakage requiring shift QC. |
| **Customer** | Preserving Night Owl protects **16.89% of post-launch order volume** and an **85.72% repeat cohort** without eroding daytime revenue. Consolidating low-density cities into 2 hubs preserves ~80% of catchment demand while keeping the 15-minute night SLA achievable. |

---

## 4. Key Risks & Mitigations

- **Catchment Loss During Hub Consolidation:** Closing 2 of 4 night stores in Hyderabad and Gurugram increases rider dispatch radii; if retained demand falls below ~72% or delivery times breach 15 minutes, margin gains shrink. *Mitigation:* A/B test 2-hub routing in one city first while monitoring `delivered_minutes` and cancellation rates.
- **Rider Cost Inflation:** Night rider payout (₹58/order) is already 67% above daytime average (₹34.81). A +20% surge in night rider costs without restructuring would deepen 8-week losses by **−₹340k** (to −₹972k). *Mitigation:* Bundle high-density 00:00–02:00 orders and test a ₹299 minimum-basket fee waiver rather than blanket free delivery.
- **Refund Leakage:** Elevated night refund rates (2.72% GMV; 4.62% of orders) represent **₹379k** in 8-week refunded GMV. *Mitigation:* Audit SKU freshness and packing checklists on night shifts in Mumbai (2.82%) and Bengaluru (2.78%).

---

## 5. Recommended Next Steps (30-60-90 Day Execution)

1. **Immediate (Week 17 / Days 1–7):** Sunset the Free-Delivery experiment globally; reinstate the ₹25 night delivery fee for all users; launch night dark-store QC audit to cut night refund rate from 2.72% toward the 1.81% daytime baseline.
2. **Short-Term (Weeks 18–20 / Days 8–30):** Pilot 4→2 hub store consolidation in **Hyderabad** (worst CM at −₹52.14/order) and test an **00:00–02:00 IST** operating window vs 2-hub 00:00–04:00 in **Gurugram**, measuring realized store-cost savings, SLA compliance, and volume retention.
3. **Medium-Term (Days 31–90):** Introduce a basket-size incentive (e.g., reduced fee only above ₹600 GMV) to close the ₹100 night AOV gap (₹475 vs ₹575 daytime), and re-evaluate 4-store reopening in Hyderabad/Gurugram only once demand exceeds **38 orders/store-night**.
