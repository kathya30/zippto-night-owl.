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
