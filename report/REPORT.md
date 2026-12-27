# Zippto Night Owl: do late-night orders make or lose money, and does free delivery build a habit?

**Parcha Kathyayani** · India AI Open Round 2 · Data Analyst (Gen AI) · Build. Dashboard: [https://zippto-night-owl-86tsdwasazfvj4xz6mcbrs.streamlit.app/](https://zippto-night-owl-86tsdwasazfvj4xz6mcbrs.streamlit.app/) · Repo: [https://github.com/kathya30/zippto-night-owl.](https://github.com/kathya30/zippto-night-owl.)

Data: Zippto v1.1 dataset, 340,249 raw order rows, 16 weeks (3 Aug to 22 Nov 2026), 4 cities, 28 stores (16 night-enabled), 42,000 customers. Night = 00:00 to 04:00 IST, launched 28 Sep 2026 (week 9).

## 1. CFO memo

**To:** CFO · **Re:** Night Owl (00:00 to 04:00 IST) · **Period:** the 8 weeks since launch, 28 Sep to 22 Nov 2026

**Decision: keep Night Owl, end free night delivery, and right-size night stores.** Keep the ₹25 night fee for everyone and run Bengaluru 4, Mumbai 3, Gurugram 2, Hyderabad 2 night stores (today: 4 in each city). Re-measure after 8 weeks. Nights lost ₹6.32 lakh in the last 8 weeks; the same demand on this plan would earn about ₹2.76 lakh per 8 weeks, if the consolidated stores keep their city's night demand.

**Who is right.** The CFO is right that nights burn cash today. Growth is wrong that free delivery builds a habit. But nights are not broken: each night order pays for its own rider and packaging. The loss comes from fixed store cost spread over too few orders, and that can be fixed.

**1. Nights lose ₹21.52 per order; days make ₹97.17.** A night order brings ₹113.71 of net revenue (22% of GMV after discount, plus the fee), then pays ₹58 rider, ₹7 packaging and ₹70.23 of store cost (₹2,300 a store-night over about 33 orders). Orders rose 21% a week after launch, but weekly margin fell from ₹17.46 lakh to ₹16.75 lakh. Day orders held at about 17.9k to 18.0k a week, so nights did not eat into days.

**2. Density decides.** Before store cost a night order earns ₹48.71 (about ₹62 with the ₹25 fee), so a store-night breaks even at about 37 orders. Orders per store-night: Bengaluru 45.0, Mumbai 40.1, Gurugram 23.4, Hyderabad 22.6. Hyderabad loses the most per night order (-₹52.14).

**3. Free delivery buys a short bump at ₹25 an order.** In the randomised test (21,098 vs 20,902 users, balanced), free delivery raised night orders 14.9%, but the lift fell from +37% in week 1 to 0% in week 8. It did not get more people to try nights (+0.35 pp, p = 0.38), and early night users were no stickier (52.6% vs 54.8% still ordering in weeks 7-8). Margin per user fell ₹7.47 over 8 weeks (95% CI -₹13.77 to -₹1.16).

### Risks

- **Consolidation may lose demand.** Fewer stores means longer rides; nights already take 12.5 minutes against 9.1 by day. Pilot in Gurugram first and track orders, on-time and cancels weekly. The plan stays profitable if consolidated cities keep at least 75% of their night demand, and beats today's loss even if they keep only 60%. The dashboard simulator tests other values.
- **Short history.** 8 weeks in the festive season, no winter or summer data.
- **Cost assumptions.** A flat 22% goods margin and a fixed ₹2,300 per store-night. If refunds also lose their goods margin, night margin is -₹24.36; as a full cash loss, -₹34.44. Either way the decision holds.
- **The test covered existing customers only.** Free delivery as a new-user acquisition tool was not tested.

## 2. The 12 business questions

All on cleaned, delivered orders. Night = 00:00 to 04:00 IST; since launch = on or after 28 Sep 2026 00:00 IST. Every answer comes from the query of the same number in `sql/05_questions.sql`, run by `src/questions.py`; results are in `outputs/questions/` and the queries are printed in the appendix.

| # | Question | Answer |
|---|---|---|
| Q1 | Delivered orders after cleaning (all 16 weeks) | 316,981 |
| Q2 | Net GMV (GMV minus refunds) by city since launch, ranked | 1. Bengaluru ₹32,123,771.74 (₹3.21 Cr) · 2. Mumbai ₹29,164,027.49 (₹2.92 Cr) · 3. Gurugram ₹17,017,372.66 (₹1.70 Cr) · 4. Hyderabad ₹16,815,852.52 (₹1.68 Cr) |
| Q3 | Share of orders since launch that are night orders (%) | 16.89% (29,343 of 173,726) |
| Q4 | Average order value (GMV) of night and day orders since launch | Night ₹475.08 · Day ₹575.30 |
| Q5 | On-time % (delivered within the promised minutes) for night and day orders since launch | Night 80.31% · Day 66.58% |
| Q6 | Contribution margin per order, night and day, since launch (incl. store-nights with no orders) | Night -₹21.52 · Day ₹97.17 |
| Q7 | City with the most negative contribution margin per night order (since launch) | Hyderabad (-₹52.14 per night order; next Gurugram -₹50.65) |
| Q8 | Night repeat rate: of customers with a night order since launch, % with 2 or more | 85.72% (7,687 of 8,968) |
| Q9 | Refund rate (refunded GMV as % of GMV), night and day, since launch | Night 2.72% · Day 1.81% |
| Q10 | Duplicate order rows removed | 3,685 (2,142 same-system + 1,543 cross-system) |
| Q11 | Raw rows with timestamps in UTC | 102,224 of 340,249 |
| Q12 | Experiment: night orders per assigned user since launch, by group, and % lift | Free delivery 0.7467 · Control 0.6501 · Lift +14.85% |

- **Q6 margin** follows the cost sheet exactly: net revenue = 22% × (GMV − discount) + delivery fee. The cost sheet doesn't say how a refund hits margin, so the sensitivity is shown in section 4. The store cost total covers all 896 night-enabled store-nights since launch; none had zero orders (fewest was 10).
- **Q10** counts duplicates among non-test rows (2,142 same-system + 1,543 cross-system, of which 123 were refund rows). Counting the raw file before removing tests gives 3,702, because 17 test rows were duplicated too.
- **Q11** counts every raw row ending in Z, test rows included. All of them are `legacy_pos` rows.
- **Q5:** night on-time looks better (80% vs 67%) only because nights promise 15 minutes and days 10. Nights are actually slower: 12.5 vs 9.1 minutes on average.

## 3. Data quality and cleaning (M1)

Every fix is in `sql/02_clean.sql`; every count below is computed by `sql/04_data_quality.sql` (`outputs/dq_log.csv`).

| item | issue | detail | rows | action |
|---|---|---|---|---|
| 1 | Test orders | is_test=True, customer C_TEST_QA, order id T..., GMV Rs 1; all three flags agree | 917 | Removed |
| 2 | Test-flag agreement | rows where the three test signals disagree | 0 | None found, so no judgement call needed |
| 3 | Same-system duplicates | same order_id twice from the same source system (rows removed) | 2142 | Kept one row per order_id |
| 4 | Cross-system duplicates | same order logged by app (IST) and legacy_pos (UTC) (rows removed) | 1543 | Kept the app row |
| 5 | Cross-system clock check | cross-system pairs 5h30 apart in raw clocks and identical after +5:30 | 1543 | Confirms legacy_pos is UTC |
| 6 | Duplicate copies that disagree | duplicate groups that differ on any value after the fixes | 0 | Dropping copies loses nothing |
| 7 | City spellings | rows whose raw city is not one of the 4 canonical names (13 raw variants) | 102359 | Mapped to 4 cities |
| 8 | City vs store prefix | cleaned rows whose city disagrees with the store city | 0 | None found; mapping verified |
| 9 | UTC timestamps | raw rows stamped in UTC (all legacy_pos rows, ending in Z) | 102224 | Converted to IST (+5:30) |
| 10 | UTC rows that would change bucket | clean orders whose night/day flag flips without the fix | 16043 | Fixed by item 9 |
| 11 | Refund rows | status REFUNDED, id <order>-R, negative GMV (after dedup) | 10005 | Not orders; amount netted onto the parent order |
| 12 | Refund timing | refunds whose own timestamp falls in a different night/day bucket than the parent order | 4303 | Refund booked at the parent order's hour |
| 13 | Orphan refunds | refund rows with no parent order | 0 | None found |
| 14 | Cancelled orders | no delivery time, no revenue | 8661 | Kept for cancel rate; excluded from GMV and margin |
| 15 | Night-time rows at non-night stores | 00:00-04:00 IST rows at stores without night service (after dedup) | 1251 | All are refund rows stamped 6h after day orders (1251 refund rows); fixed by item 12, 0 delivered orders left |
| 16 | Night-time rows before launch | 00:00-04:00 IST rows dated before 28 Sep (after dedup) | 1461 | All are refund rows (1461); fixed by item 12, 0 delivered orders left |
| 17 | Delivered orders missing a delivery time | DELIVERED rows with no delivered_minutes | 0 | None found |
| 18 | Customers missing from experiment | clean orders whose customer has no experiment assignment | 0 | None found |

**Reconciliation:** Raw rows 340,249 → minus test rows -917 → minus duplicate rows -3,685 → minus refund rows (netted onto orders) -10,005 → = real orders 325,642 → of which cancelled 8,661 → of which delivered 316,981.

**Why the timezone matters for a midnight window.** A legacy order placed at 01:30 IST is stored as 20:00 UTC. Read as IST, it would fall in the evening, while a 07:00 IST morning order stored at 01:30 UTC would look like a night order, even before nights launched. Without the fix 16,043 orders land in the wrong bucket. The proof that legacy_pos is UTC: all 1,543 cross-system duplicate pairs sit exactly 5h30 apart and become identical after conversion.

**Cleaning decision I'd defend: refunds are not orders.** Counting them would inflate order counts and cut AOV. Their money still matters, so each refund is netted onto its parent order and booked at the parent's hour. Refund rows are stamped about 6 hours after the order, so 4,303 would otherwise land in the wrong band: an 18:00 order refunded at 00:00 would look like a night loss.

**Independent check:** the whole cleaning and margin logic was re-written in pandas without SQL (`src/validate.py`). All 10 headline metrics match to the paisa. `tests/test_pipeline.py` adds 22 automated checks: reconciliation, one row per order, canonical cities, store-cost fully allocated, the margin formula, the fee policy per group, and the SQL guardrails.

## 4. Unit economics (M2)

Contribution margin = net revenue − rider cost (by hour) − ₹7 packaging − night store cost. Night store cost is ₹2,300 per night-enabled store per night since launch (16 stores × 56 nights = 896 store-nights = ₹20.6 lakh), spread over that store-night's delivered orders.

| Band (since launch) | Orders | AOV | Net revenue | Rider | Pack | Store | Margin/order | Margin total |
|---|---|---|---|---|---|---|---|---|
| Night 00-04 | 29343 | 475.08 | 113.71 | 58.0 | 7.0 | 70.23 | -21.52 | -₹6.32 lakh |
| Morning 06-12 | 30545 | 573.51 | 138.61 | 34.0 | 7.0 | 0.0 | 97.61 | ₹29.82 lakh |
| Afternoon 12-17 | 39435 | 579.37 | 139.88 | 34.0 | 7.0 | 0.0 | 98.88 | ₹38.99 lakh |
| Evening 17-22 | 59747 | 573.48 | 138.58 | 34.0 | 7.0 | 0.0 | 97.58 | ₹58.30 lakh |
| Late 22-24 | 14656 | 575.48 | 139.02 | 42.0 | 7.0 | 0.0 | 90.02 | ₹13.19 lakh |

![](figures/01_unit_economics_waterfall.png)

![](figures/02_margin_by_city.png)

![](figures/03_density_vs_breakeven.png)

| City | Orders/store-night | Min | Max | Margin before store, ₹25 fee | …free delivery | Break-even, ₹25 fee | …free delivery |
|---|---|---|---|---|---|---|---|
| Bengaluru | 45.0 | 24 | 66 | 61.83 | 38.37 | 37.2 | 59.9 |
| Mumbai | 40.1 | 21 | 61 | 61.93 | 36.47 | 37.1 | 63.1 |
| Gurugram | 23.4 | 10 | 35 | 61.08 | 36.49 | 37.7 | 63.0 |
| Hyderabad | 22.6 | 12 | 34 | 63.28 | 37.31 | 36.3 | 61.6 |

**Are night orders margin-positive?** Not fully loaded: -₹21.52 per order and -₹6.32 lakh in 8 weeks. Before fixed store cost they are: ₹48.71 on average. In the fee-paying group Bengaluru and Mumbai already clear break-even density; Gurugram and Hyderabad run at about half of it.

**Refund sensitivity (Q6).** Cost-sheet formula: night -₹21.52, day ₹97.17. If a refund also loses its 22% goods margin: night -₹24.36, day ₹94.88. If a refund is a full cash loss: night -₹34.44, day ₹86.76. Nights are refunded more (2.72% of GMV vs 1.81%), so they get worse under every view, and the decision doesn't change.

## 5. Experiment readout (M4)

Free delivery = ₹0 night fee vs ₹25 for control (day fee ₹15 for both, verified in the data). All 42,000 customers were assigned on 28 Sep; outcomes cover the 8 weeks since launch. Code: `src/experiment.py`; outputs: `outputs/experiment_*`.

### Randomisation check

Sample ratio: 21,098 free delivery vs 20,902 control, χ² p = 0.339: no mismatch. Pre-launch behaviour is balanced (below). Tenure differs by 3 days (p = 0.009) but the standardised difference is only 0.026; with six balance tests, one small difference is expected by chance.

| metric | control | free_delivery | diff | std_mean_diff | p |
|---|---|---|---|---|---|
| pre_orders | 3.414 | 3.408 | -0.007 | -0.002 | 0.826 |
| pre_gmv | 1972.911 | 1961.779 | -11.131 | -0.006 | 0.534 |
| pre_margin | 333.569 | 331.398 | -2.171 | -0.007 | 0.484 |
| tenure_days | 256.569 | 253.617 | -2.952 | -0.026 | 0.009 |
| city_mix |  |  |  |  | 0.492 |
| pre_aov | 577.87 | 575.71 | -2.16 |  | 0.128 |

### Effects (free delivery − control), 95% CI

| Metric | Control | Free | Diff | CI low | CI high | p | Holm sig. |
|---|---|---|---|---|---|---|---|
| Night conversion (share of users with 1+ night order) | 21.18 | 21.53 | 0.35 | -0.43 | 1.14 | 0.3773 | False |
| Night orders per user (8 weeks) | 0.6501 | 0.7467 | 0.0966 | 0.067 | 0.1262 | 0.0 | True |
| Day orders per user (spillover) | 3.4213 | 3.4539 | 0.0326 | -0.026 | 0.0912 | 0.2752 | False |
| Night orders per user, CUPED (variance cut 0%) | 0.6501 | 0.7467 | 0.0966 | 0.067 | 0.1262 | 0.0 | True |
| All orders per user, CUPED (variance cut 32%) | 4.0714 | 4.2006 | 0.1334 | 0.0794 | 0.1874 | 0.0 | True |
| Night AOV | 474.54 | 475.54 | 0.99 | -4.22 | 6.33 | 0.717 | False |
| Night margin per order, before store cost | 61.99 | 37.26 | -24.73 | -25.81 | -23.57 | 0.0005 | True |
| Night margin per user, before store cost | 40.3 | 27.82 | -12.48 | -14.16 | -10.8 | 0.0 | True |
| Total margin per user, all hours, before store cost | 371.84 | 364.37 | -7.47 | -13.77 | -1.16 | 0.0204 | False |

Methods: two-proportion z-test for conversion; Welch t-tests for per-user means; customer-level (clustered) bootstrap, 2,000 resamples, for per-order ratios, because orders from one customer aren't independent; CUPED with pre-launch orders. CUPED cuts variance 32% for total orders but 0% for night orders, because nobody could order at night before launch. Significance is Holm-corrected across all metrics.

![](figures/04_novelty_decay.png)

**Novelty effect: yes, and it's large.** The lift is +2.9 night orders per 100 users in week 1 (+37%) and -0.0 in week 8 (CI -0.6 to +0.6). The relative lift falls 4.21 points a week (p = 0.0022), and weeks 7-8 are significantly below weeks 1-2 (p < 0.001). The 15% average overstates the long-run effect, which looks close to zero; the ₹25 cost per order is permanent.

**No habit.** Of users who ordered at night in week 1, 52.6% (free) vs 54.8% (control) still ordered at night in weeks 7-8 (p = 0.2158). Free delivery brought more people in week 1, but they didn't stay.

### Who responds? (heterogeneity)

| segment | level | users | control | free_delivery | lift | ci_low | ci_high | rel_lift_pct | interaction_p |
|---|---|---|---|---|---|---|---|---|---|
| city | Bengaluru | 14374 | 0.6646 | 0.7359 | 0.0713 | 0.0208 | 0.1219 | 10.7 | 0.3209 |
| city | Gurugram | 7527 | 0.628 | 0.7654 | 0.1374 | 0.0665 | 0.2083 | 21.9 | 0.3209 |
| city | Hyderabad | 7458 | 0.6449 | 0.7124 | 0.0675 | -0.0017 | 0.1367 | 10.5 | 0.3209 |
| city | Mumbai | 12641 | 0.6503 | 0.7681 | 0.1178 | 0.0636 | 0.172 | 18.1 | 0.3209 |
| pre_freq | light | 14000 | 0.6531 | 0.7398 | 0.0867 | 0.0353 | 0.1382 | 13.3 | 0.8055 |
| pre_freq | medium | 14000 | 0.6337 | 0.7439 | 0.1102 | 0.0595 | 0.161 | 17.4 | 0.8055 |
| pre_freq | heavy | 14000 | 0.6631 | 0.7564 | 0.0934 | 0.0417 | 0.145 | 14.1 | 0.8055 |
| tenure | newer | 14000 | 0.6503 | 0.7032 | 0.0528 | 0.0023 | 0.1034 | 8.1 | 0.0805 |
| tenure | mid | 14000 | 0.6424 | 0.7768 | 0.1344 | 0.0832 | 0.1857 | 20.9 | 0.0805 |
| tenure | older | 14000 | 0.6575 | 0.761 | 0.1035 | 0.0514 | 0.1555 | 15.7 | 0.0805 |

Gurugram and Mumbai, and mid-tenure customers, show bigger lifts, but no interaction test is significant at 5%, so one policy fits every segment. Power: the minimum detectable effect on night orders per user was 6.5%, so a real habit effect of meaningful size would have shown.

### Could this result be wrong? Where I'd push back on myself

- **Interference through shared store cost.** Free-delivery orders lower the store cost per order for control users at the same store, so fully loaded margin per order isn't a clean A/B metric. The causal margin metrics exclude store cost; store cost is handled in the policy model.
- **No sessions data.** Conversion here means a user placed at least one night order. A fee could still move browse-to-order conversion that the data can't see.
- **8 weeks in the festive season.** Decay could continue, or seasonal demand could hide part of it.
- **Existing users only.** Free delivery could work differently as an acquisition offer.
- **Half-and-half rollout.** At 100% free delivery, store density would rise and cost per order fall. The policy model scales each group's behaviour to the whole base, and free delivery still loses in every city.

## 6. What to do: the policy model (M6)

`sql/06_policy.sql` scales each randomised group's night orders per user to every customer in the city, then charges ₹2,300 per store-night for 1 to 4 stores. 'Long run' assumes the free-delivery lift has faded to zero, as weeks 7-8 show.

![](figures/06_policy_pnl.png)

| City | Today | Stores (plan) | Orders/store-night (plan) | Plan: ₹25 fee | ₹25 fee, 4 stores | Free delivery, plan stores, long run |
|---|---|---|---|---|---|---|
| Bengaluru | -₹0.18 lakh | 4 | 42.6 | ₹0.75 lakh | ₹0.75 lakh | -₹1.49 lakh |
| Mumbai | -₹0.84 lakh | 3 | 48.9 | ₹1.23 lakh | -₹0.06 lakh | -₹0.87 lakh |
| Gurugram | -₹2.65 lakh | 2 | 42.2 | ₹0.31 lakh | -₹2.27 lakh | -₹0.85 lakh |
| Hyderabad | -₹2.64 lakh | 2 | 42.9 | ₹0.47 lakh | -₹2.11 lakh | -₹0.78 lakh |

Ending free delivery alone helps Bengaluru and Mumbai most; consolidation is what fixes Gurugram and Hyderabad. Free delivery loses money at every store count once its lift fades. The interactive simulator on the dashboard lets you change the fee, store counts and the share of demand kept after consolidation.

## 7. Bonus analysis

**Do night users order more by day?** No. Compared with customers who never ordered at night, the change in day orders per week (before vs after launch) is -0.0018 for light night users (p = 0.7631) and -0.0095 for regular ones (p = 0.0449), a slight drop. The randomised test agrees: free delivery moved day orders by +0.033 per user (p = 0.28). Night demand is additional, but it doesn't spill into the day.

**4-week night demand forecast (23 Nov to 20 Dec).** Daily night orders settled after a launch-week bump. Three models were backtested on the last 14 nights; each city uses the one with the lowest error (All cities: mean_14 2.94%, Bengaluru: holt_winters 5.96%, Gurugram: mean_14 5.82%, Hyderabad: mean_14 9.15%, Mumbai: seasonal_naive_7 9.08% MAPE). Forecast: about 3,552 night orders a week (Bengaluru 1,213, Mumbai 1,111, Gurugram 640, Hyderabad 604). If free delivery ends, the 8-week average lift says at most about 7% fewer; with the lift already near zero in week 8, the real drop should be smaller.

![](figures/07_forecast.png)

**NIGHT15 promo.** 5,317 night orders since launch used NIGHT15 (about ₹60 off), giving up ₹0.70 lakh of goods margin. It wasn't randomised, so its lift can't be measured; it's the next leak to review after the fee and store decisions.

**Night hour profile.** 00:00 41.9%, 01:00 30.0%, 02:00 18.1%, 03:00 10.1% of night orders. Margin per order is the same in every night hour, so the fixed store cost, not the hour, drives the loss.

## 8. The Gen AI layer

- **Ask the data (dashboard tab).** Plain-English questions become SQL. With an `ANTHROPIC_API_KEY`, Claude writes DuckDB SQL from the schema, the governed metric definitions and worked examples from the 12 questions. Without a key, an offline semantic engine maps the question to the same governed metrics, so the public dashboard always works.
- **Guardrails.** Every query passes `src/ai/guard.py` (one read-only SELECT, known tables only, no file functions, a row cap) and runs in an in-memory warehouse with external file access switched off. Failed SQL gets one automatic repair attempt.
- **Grounding check.** The written answer is checked number by number against the result table; any number that isn't in the table is flagged on screen. The AI CFO brief is checked the same way against a fact sheet of computed numbers.
- **Measured accuracy.** `tests/ask_eval.json` holds 16 questions with answers from the pipeline. The offline engine answers 16 of 16 correctly (`python src/eval_ask.py`; add `--claude` to score the Claude route too).
- **Auto-insight cards.** The Overview tab's findings are generated from the outputs (`src/ai/insights.py`), each with its number, why it matters and its source file, so they update if the data changes.

## 9. AI judgment (M7)

**Where AI helped.** Claude was used as a pair analyst: first-pass profiling queries, drafts of the DuckDB cleaning SQL, boilerplate for the bootstrap, CUPED and forecasting code, the Streamlit layout, and the text-to-SQL feature.

**How it was checked.** The full cleaning and margin logic was re-implemented separately in pandas and matched exactly; every data-quality count reconciles end to end; 22 automated tests guard the pipeline; one night order was checked by hand against the cost sheet; the fee per group and hour was verified in the data; and every store-night was confirmed to have orders, so no fixed cost was silently dropped.

**One place the AI was wrong.** While profiling, a query showed night orders at stores that aren't night-enabled. The first AI reading was 'another planted issue: drop them'. Tracing the rows showed they were refund rows, stamped 6 hours after 18:00-22:00 day orders. Dropping them would have hidden the real issue, and keeping them at their own timestamp would have charged day refunds to nights. The fix was to book refunds at the parent order's hour, which is how the 6-hour refund lag was found.

**Where its suggestion wasn't taken.** An earlier draft netted refunds out of net revenue for Q6. The cost sheet defines net revenue without refunds, so the headline follows the cost sheet and the refund view is shown as a sensitivity. The policy model's assumption that consolidated stores keep their demand is stated as a risk, not presented as a finding.

## 10. Assumptions

- Margin is calculated on delivered orders. Cancelled orders carry no revenue and no cost, since the data doesn't show whether a rider was dispatched.
- Weeks start Monday 3 Aug. A night belongs to the calendar date of its 00:00 to 04:00 window.
- Hour bands: Night 00-04, Morning 06-12, Afternoon 12-17, Evening 17-22, Late 22-24. There are no orders from 04:00 to 06:00.
- On-time means delivered minutes ≤ promised minutes. Repeat rate is the share of customers with 2 or more delivered orders in the slice.
- The duplicate kept is the app row (native IST). All duplicate copies agree on every value after the fixes, so the choice loses nothing.

## Appendix: queries for the 12 questions

### Q1. Delivered orders after cleaning (all 16 weeks)

```sql
SELECT count(*) AS delivered_orders FROM delivered;
```

### Q2. Net GMV (GMV minus refunds) by city since launch, ranked

```sql
SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rank,
       city,
       round(sum(gmv), 2)                 AS gmv,
       round(sum(refund_amount), 2)       AS refunds,
       round(sum(gmv - refund_amount), 2) AS net_gmv
FROM delivered WHERE since_launch
GROUP BY city ORDER BY rank;
```

### Q3. Share of orders since launch that are night orders (%)

```sql
SELECT count(*) FILTER (WHERE is_night) AS night_orders,
       count(*) AS all_orders,
       round(100.0 * count(*) FILTER (WHERE is_night) / count(*), 2) AS night_share_pct
FROM delivered WHERE since_launch;
```

### Q4. Average order value (GMV) of night and day orders since launch

```sql
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       count(*) AS orders,
       round(avg(gmv), 2) AS aov
FROM delivered WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;
```

### Q5. On-time % (delivered within the promised minutes) for night and day orders since launch

```sql
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       count(*) AS orders,
       round(100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM delivered WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;
```

### Q6. Contribution margin per order, night and day, since launch (incl. store-nights with no orders)

```sql
-- Net revenue = 22% x (GMV - discount) + delivery fee (cost sheet). Store cost total is taken from every
-- night-enabled store-night since launch, so a store-night with zero orders would still be charged.
WITH variable AS (
  SELECT is_night, count(*) AS orders, sum(margin_before_store_cost) AS variable_margin
  FROM order_margin WHERE since_launch GROUP BY 1
), store AS (
  SELECT sum(night_store_cost) AS total_store_cost, count(*) AS store_nights,
         count(*) FILTER (WHERE night_orders = 0) AS empty_store_nights
  FROM store_night_cost
)
SELECT CASE WHEN v.is_night THEN 'Night' ELSE 'Day' END AS band,
       v.orders,
       round(v.variable_margin / v.orders, 2) AS margin_before_store_cost,
       CASE WHEN v.is_night THEN s.store_nights ELSE 0 END AS store_nights,
       CASE WHEN v.is_night THEN s.empty_store_nights ELSE 0 END AS empty_store_nights,
       CASE WHEN v.is_night THEN s.total_store_cost ELSE 0 END AS store_cost,
       round((v.variable_margin - CASE WHEN v.is_night THEN s.total_store_cost ELSE 0 END) / v.orders, 2) AS cm_per_order,
       round(v.variable_margin - CASE WHEN v.is_night THEN s.total_store_cost ELSE 0 END, 0) AS cm_total
FROM variable v CROSS JOIN store s ORDER BY 1 DESC;
```

### Q7. City with the most negative contribution margin per night order (since launch)

```sql
WITH variable AS (
  SELECT city, count(*) AS night_orders, sum(margin_before_store_cost) AS variable_margin
  FROM order_margin WHERE is_night AND since_launch GROUP BY 1
), store AS (
  SELECT city, sum(night_store_cost) AS store_cost FROM store_night_cost GROUP BY 1
)
SELECT rank() OVER (ORDER BY (v.variable_margin - s.store_cost) / v.night_orders) AS rank,
       v.city, v.night_orders,
       round((v.variable_margin - s.store_cost) / v.night_orders, 2) AS cm_per_night_order
FROM variable v JOIN store s USING (city) ORDER BY rank;
```

### Q8. Night repeat rate: of customers with a night order since launch, % with 2 or more

```sql
WITH per_customer AS (
  SELECT customer_id, count(*) AS night_orders
  FROM delivered WHERE is_night AND since_launch GROUP BY 1
)
SELECT count(*) AS night_customers,
       count(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       round(100.0 * count(*) FILTER (WHERE night_orders >= 2) / count(*), 2) AS night_repeat_rate_pct
FROM per_customer;
```

### Q9. Refund rate (refunded GMV as % of GMV), night and day, since launch

```sql
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       round(sum(refund_amount), 2) AS refunded_gmv,
       round(sum(gmv), 2) AS gmv,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct,
       round(100.0 * avg(CASE WHEN refund_amount > 0 THEN 1 ELSE 0 END), 2) AS orders_refunded_pct
FROM delivered WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;
```

### Q10. Duplicate order rows removed

```sql
WITH groups AS (
  SELECT order_id, count(*) AS n, count(DISTINCT source_system) AS systems,
         bool_or(is_refund_row) AS is_refund
  FROM stg_no_test GROUP BY 1 HAVING count(*) > 1
)
SELECT CAST(sum(n - 1) AS BIGINT) AS duplicate_rows_removed,
       CAST(sum(n - 1) FILTER (WHERE systems = 1) AS BIGINT) AS same_system,
       CAST(sum(n - 1) FILTER (WHERE systems > 1) AS BIGINT) AS cross_system,
       CAST(sum(n - 1) FILTER (WHERE is_refund) AS BIGINT)   AS of_which_refund_rows,
       (SELECT count(*) FROM stg_no_test) - (SELECT count(*) FROM stg_dedup) AS check_rows_before_minus_after,
       (SELECT count(*) - count(DISTINCT order_id) FROM stg_orders) AS duplicate_rows_incl_test
FROM groups;
```

### Q11. Raw rows with timestamps in UTC

```sql
SELECT count(*) FILTER (WHERE is_utc) AS utc_rows,
       count(*) AS raw_rows,
       count(*) FILTER (WHERE is_utc AND NOT is_test) AS utc_rows_excluding_test,
       count(*) FILTER (WHERE is_utc AND source_system <> 'legacy_pos') AS utc_rows_not_legacy
FROM stg_orders;
```

### Q12. Experiment: night orders per assigned user since launch, by group, and % lift

```sql
WITH users AS (
  SELECT experiment_group, count(*) AS assigned_users FROM experiment GROUP BY 1
), night AS (
  SELECT experiment_group, count(*) AS night_orders
  FROM delivered WHERE is_night AND since_launch GROUP BY 1
), rates AS (
  SELECT u.experiment_group, u.assigned_users, coalesce(n.night_orders, 0) AS night_orders,
         coalesce(n.night_orders, 0) / u.assigned_users AS per_user
  FROM users u LEFT JOIN night n USING (experiment_group)
)
SELECT experiment_group, assigned_users, night_orders,
       round(per_user, 4) AS night_orders_per_user,
       round(100 * (per_user / (SELECT per_user FROM rates WHERE experiment_group = 'control') - 1), 2) AS lift_vs_control_pct
FROM rates ORDER BY experiment_group;
```

### Q6b. Sensitivity for Q6: how much the refund treatment moves night and day margin

```sql
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       round(avg(contribution_margin), 2) AS cm_cost_sheet,
       round(avg(contribution_margin - refund_hit_goods_margin), 2) AS cm_refund_lowers_goods_margin,
       round(avg(contribution_margin - refund_hit_full_cash), 2) AS cm_refund_full_cash_loss
FROM order_margin WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;
```
