# 20-minute walkthrough notes

The AI walkthrough asks you to explain what you built, how, what broke and how you fixed it. These notes follow that order. Say it in your own words; the numbers are here so you don't have to look them up.

## 0. The one-line answer (30 seconds)

Nights lose ₹21.52 per order today, but only because ₹2,300 of fixed store cost per store-night is spread over too few orders. Free delivery gives a novelty bump that fades to zero by week 8 and doesn't build a habit. Keep nights, keep the ₹25 fee, cut night stores where density is low: -₹6.32 lakh becomes about +₹2.76 lakh per 8 weeks.

## 1. How the project flows (2 minutes)

Raw CSVs → `sql/01_staging.sql` (type everything, map cities, UTC→IST) → `sql/02_clean.sql` (tests out, duplicates out, refunds netted) → `sql/03_unit_economics.sql` (margin per order) → `sql/05_questions.sql` (12 answers) → `src/experiment.py` (A/B) → `sql/06_policy.sql` (what-if) → dashboard and report. `scripts/run_all.sh` rebuilds it all in about 20 seconds, and `src/validate.py` re-does the core maths in pandas to prove the SQL is right.

## 2. Cleaning decisions (3 minutes) — expect "which cleaning decision would you defend?"

- **Test orders (917):** three signals agree: `is_test`, customer `C_TEST_QA`, ids starting `T`, GMV ₹1.
- **Duplicates (3,685):** 2,142 same-system copies and 1,543 orders logged by both the app (IST) and legacy POS (UTC). I kept the app row. After the fixes, no duplicate copies disagree on any value, so the choice loses nothing.
- **Timezones (102,224 UTC rows):** every legacy_pos timestamp ends in Z. Proof it's UTC: all 1,543 cross-system pairs are exactly 5h30 apart and identical after +5:30. Without the fix, 16,043 orders land in the wrong night/day bucket. Example: an order at 01:30 IST is stored as 20:00 UTC and would look like an evening order.
- **Refunds (10,005 rows) — the one to defend:** refunds aren't orders, so counting them inflates order counts and lowers AOV. I netted each refund onto its parent order and booked it at the parent's hour, because refund rows are stamped about 6 hours later; 4,303 would otherwise switch between night and day. This is also what explains the 1,251 "night rows at day-only stores": they're all refund rows.

## 3. Margin (3 minutes) — expect "how did you compute margin?"

Cost sheet: net revenue = 22% × (GMV − discount) + delivery fee. Then subtract rider cost by hour (₹58 at night, ₹34 by day, ₹42 late), ₹7 packaging, and the night store cost: ₹2,300 per night-enabled store per night, shared by that store-night's orders.

**Worked example to say out loud:** order O0165969, Mumbai, 02:32 on 4 Oct, free-delivery group. GMV ₹304.57, no discount, fee ₹0. 22% × 304.57 = ₹67.01. Minus rider ₹58, packaging ₹7, store cost ₹2,300 ÷ 44 orders that night = ₹52.27. Margin = **-₹50.27**. The pipeline gives the same.

"Including store-nights with no orders": I built a table of every night-enabled store × every night since launch (16 × 56 = 896) and charged ₹2,300 to each, whether or not it had orders. None had zero orders (fewest 10), but the query would count them.

Refunds: the cost sheet doesn't mention them, so the headline follows it exactly. If a refund also loses its 22% goods margin, nights are -₹24.36; if it's a full cash loss, -₹34.44. The decision is the same.

## 4. The experiment (5 minutes) — expect "could your result be wrong?"

- **Randomisation is sound:** 21,098 vs 20,902 users (sample-ratio p = 0.34). Pre-launch orders, GMV, margin, AOV and city mix are balanced. Tenure differs by 3 days (p = 0.009) but the standardised difference is tiny (0.026).
- **Headline:** +14.85% night orders per user. But conversion (trying nights at all) didn't move: +0.35 pp, p = 0.38. So free delivery made existing night users order a bit more; it didn't bring new ones.
- **Novelty:** lift +37% in week 1 → 0% in week 8, falling about 4.2 points a week (p = 0.002). Weeks 7-8 are significantly below weeks 1-2.
- **Habit check:** of week-1 night users, 52.6% (free) vs 54.8% (control) still ordered at night in weeks 7-8. No difference, so no habit.
- **Money:** every free-delivery night order earns ₹24.73 less. Total margin per user over 8 weeks: -₹7.47 (95% CI -₹13.77 to -₹1.16), even counting the extra orders.
- **Methods, in plain words:** z-test for a share; Welch t-test for averages per user; for per-order averages I resampled customers (bootstrap), because one customer's orders aren't independent; CUPED uses each customer's pre-launch orders to reduce noise (it helps total orders by 32% but not night orders, because nobody could order at night before launch); Holm correction because I tested many metrics.
- **Ways it could be wrong:** (1) shared store cost: treatment orders lower the store cost per order for control users at the same store, so I kept store cost out of the A/B metrics; (2) no app-session data, so "conversion" is order-based; (3) only 8 festive-season weeks; (4) existing users only, not new-user acquisition; (5) a 50/50 test isn't a 100% rollout — the policy model scales each group to the whole base, and free delivery still loses in every city.

## 5. The AI part (3 minutes) — this track is "Gen AI", so lead with it

- **Ask the data:** plain English → SQL → answer + table + SQL shown. Claude writes the SQL when a key is set; otherwise an offline engine built on the same metric definitions answers, so the live link never breaks.
- **Why trust it:** a SQL guard (only one read-only SELECT over known tables, no file access, row cap) plus a sandboxed database; one automatic repair if the SQL fails; and a grounding check that flags any number in the written answer that isn't in the result table.
- **Measured:** 16 test questions with known answers. The offline engine gets 16/16.
- **Where AI was wrong:** while profiling, the AI suggested dropping night orders at day-only stores as "bad data". I traced them: they were refund rows stamped 6 hours after evening orders. Dropping them would have hidden the refund-timing issue.
- **Where I didn't take its suggestion:** an earlier draft subtracted refunds inside net revenue for Q6; the cost sheet doesn't, so I followed the cost sheet and moved the refund view to a sensitivity.

## 6. Recommendation and risks (2 minutes)

Keep the ₹25 fee everywhere; run 4 / 3 / 2 / 2 stores (Bengaluru / Mumbai / Gurugram / Hyderabad). Biggest risk: consolidated stores mean longer rides, and nights are already slower (12.5 vs 9.1 minutes). The plan stays profitable if those cities keep at least 75% of their night demand, so pilot in Gurugram first and watch orders, on-time and cancels weekly.

## 7. What I'd do next (1 minute)

Test a smaller night fee (₹10-15) to see the demand curve; pilot consolidation; get session data; review the NIGHT15 promo.

## Quick numbers card

| | |
|---|---|
| Raw → clean | 340,249 → 325,642 orders (316,981 delivered) |
| Night share since launch | 16.89% |
| Night vs day margin | -₹21.52 vs ₹97.17 per order |
| Night P&L, 8 weeks | -₹6.32 lakh |
| Break-even density | ~37 orders/store-night (₹25 fee), ~62 (free) |
| Density | Bengaluru 45.0 · Mumbai 40.1 · Gurugram 23.4 · Hyderabad 22.6 |
| Lift | +14.85% overall; +37% week 1 → 0% week 8 |
| Plan | +₹2.76 lakh per 8 weeks |
