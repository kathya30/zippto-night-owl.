import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai import ask as ask_engine  # noqa: E402
from ai import insights, llm  # noqa: E402
from warehouse import build, schema_text  # noqa: E402

OUT = ROOT / "outputs"
BLUE, ORANGE, AQUA, YELLOW, RED, GRAY = "#257de0", "#f47230", "#00b894", "#f2a600", "#ec4647", "#9c9c9c"
CITY_COL = {"Bengaluru": BLUE, "Mumbai": ORANGE, "Gurugram": AQUA, "Hyderabad": YELLOW}
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")

try:
    if "ANTHROPIC_API_KEY" in st.secrets and not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = st.secrets["ANTHROPIC_API_KEY"]
except Exception:
    pass


@st.cache_resource
def warehouse():
    con = build()
    return con, schema_text(con)


@st.cache_data
def load_csv(name):
    return pd.read_csv(OUT / name)


def q(sql):
    con, _ = warehouse()
    return con.execute(sql).df()


def inr(v, dec=0):
    if pd.isna(v):
        return "–"
    s = f"₹{abs(v):,.{dec}f}"
    return f"-{s}" if v < 0 else s


def lakh(v):
    if abs(v) >= 1e7:
        return f"{'-' if v < 0 else ''}₹{abs(v) / 1e7:,.2f} Cr"
    return f"{'-' if v < 0 else ''}₹{abs(v) / 1e5:,.2f} L"


def style(fig, h=360):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
                      paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h", y=1.12, x=0),
                      hoverlabel=dict(bgcolor="white"), font=dict(size=13))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.18)", zerolinecolor="rgba(128,128,128,0.5)")
    return fig


# ---------- header and filters ----------
st.title("🦉 Zippto Night Owl")
st.caption("Are 00:00-04:00 IST deliveries making or losing money, and does free night delivery build a habit? "
           "Data: cleaned v1.1 dataset, 3 Aug to 22 Nov 2026. Night launched 28 Sep (week 9).")

f1, f2, f3, f4 = st.columns([2.2, 1.2, 1.6, 1.6])
sel_cities = f1.multiselect("City", CITIES, default=CITIES)
sel_band = f2.selectbox("Time of day", ["All", "Night (00-04)", "Day"])
sel_weeks = f3.select_slider("Weeks", options=list(range(1, 17)), value=(9, 16),
                             help="Weeks start Monday 3 Aug. Night service launched in week 9.")
sel_groups = f4.multiselect("Experiment group", ["control", "free_delivery"], default=["control", "free_delivery"])

if not sel_cities or not sel_groups:
    st.warning("Pick at least one city and one experiment group.")
    st.stop()

where = [f"city IN ({', '.join(repr(c) for c in sel_cities)})",
         f"week_no BETWEEN {sel_weeks[0]} AND {sel_weeks[1]}",
         f"experiment_group IN ({', '.join(repr(g) for g in sel_groups)})"]
if sel_band == "Night (00-04)":
    where.append("is_night")
elif sel_band == "Day":
    where.append("NOT is_night")
W = " AND ".join(where)

tabs = st.tabs(["Overview", "Unit economics", "Experiment", "Drill-down", "Policy simulator", "12 questions",
                "Data quality", "Forecast & bonus", "✨ Ask the data"])

# ---------- Overview ----------
with tabs[0]:
    k = q(f"""SELECT count(*) AS orders, sum(gmv - refund_amount) AS net_gmv, avg(gmv) AS aov,
                     100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time,
                     avg(contribution_margin) AS cm, sum(contribution_margin) AS cm_total,
                     100.0 * sum(refund_amount) / sum(gmv) AS refund_rate
              FROM order_margin WHERE {W}""").iloc[0]
    canc = q(f"SELECT 100.0 * avg(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END) AS c FROM orders WHERE {W}").iloc[0]["c"]
    c = st.columns(7)
    c[0].metric("Delivered orders", f"{int(k.orders):,}")
    c[1].metric("Net GMV", lakh(k.net_gmv))
    c[2].metric("AOV", inr(k.aov, 2))
    c[3].metric("On-time", f"{k.on_time:.1f}%")
    c[4].metric("Margin / order", inr(k.cm, 2))
    c[5].metric("Margin total", lakh(k.cm_total))
    c[6].metric("Refund rate · cancel", f"{k.refund_rate:.2f}% · {canc:.1f}%")

    st.info("**Answer:** night orders lose about ₹21.5 each because ₹2,300 of store cost per store-night is spread over too few "
            "orders. Free delivery adds a short novelty bump that fades to zero by week 8 and costs ₹25 on every night order. "
            "**Recommendation:** keep nights, keep the ₹25 fee, and run 4 / 3 / 2 / 2 night stores in Bengaluru / Mumbai / "
            "Gurugram / Hyderabad. That moves nights from about -₹6.3 lakh to +₹2.8 lakh per 8 weeks, if consolidated stores keep demand.")

    wk = q(f"""SELECT week_no, count(*) FILTER (WHERE is_night) AS night, count(*) FILTER (WHERE NOT is_night) AS day,
                      sum(contribution_margin) AS cm FROM order_margin WHERE {W} GROUP BY 1 ORDER BY 1""")
    a, b = st.columns(2)
    fig = go.Figure()
    fig.add_bar(x=wk.week_no, y=wk.day, name="Day", marker_color=ORANGE, hovertemplate="Week %{x}<br>Day orders %{y:,}<extra></extra>")
    fig.add_bar(x=wk.week_no, y=wk.night, name="Night", marker_color=BLUE, hovertemplate="Week %{x}<br>Night orders %{y:,}<extra></extra>")
    fig.update_layout(barmode="stack", title="Delivered orders per week", bargap=0.25)
    a.plotly_chart(style(fig), width="stretch")
    fig = go.Figure(go.Scatter(x=wk.week_no, y=wk.cm / 1e5, mode="lines+markers", line=dict(color=BLUE, width=2),
                               hovertemplate="Week %{x}<br>Margin ₹%{y:.2f} lakh<extra></extra>"))
    fig.update_layout(title="Contribution margin per week (₹ lakh)")
    b.plotly_chart(style(fig), width="stretch")

    st.subheader("What the data says")
    cols = st.columns(4)
    for i, card in enumerate(insights.cards()):
        with cols[i % 4].container(border=True):
            st.markdown(f"**{card['title']}**")
            st.markdown(f"### {card['value']}")
            st.caption(card["detail"])
            st.markdown(f"→ {card['so_what']}")
    st.caption("Insight cards are computed from the pipeline outputs, not typed in, so they update when the data changes.")

# ---------- Unit economics ----------
with tabs[1]:
    st.markdown("Net revenue = 22% × (GMV − discount) + delivery fee (cost sheet). Contribution margin = net revenue − rider "
                "cost by hour − ₹7 packaging − night store cost (₹2,300 per night-enabled store per night, shared by that "
                "store-night's orders).")
    ue = q(f"""SELECT hour_band, count(*) AS orders, avg(net_revenue) AS net_revenue, avg(rider_cost) AS rider,
                      avg(packaging_cost) AS packaging, avg(store_cost_alloc) AS store, avg(contribution_margin) AS cm,
                      sum(contribution_margin) AS cm_total
               FROM order_margin WHERE {W} GROUP BY 1 ORDER BY min(hour_ist)""")
    a, b = st.columns([1.1, 1])
    band_pick = a.selectbox("Order type for the waterfall", ue.hour_band.tolist(), index=0)
    r = ue.set_index("hour_band").loc[band_pick]
    fig = go.Figure(go.Waterfall(
        x=["Net revenue", "Rider", "Packaging", "Night store", "Margin"],
        measure=["relative", "relative", "relative", "relative", "total"],
        y=[r.net_revenue, -r.rider, -r.packaging, -r.store, 0],
        text=[inr(r.net_revenue, 1), inr(-r.rider, 1), inr(-r.packaging, 1), inr(-r.store, 1), inr(r.cm, 1)],
        textposition="outside", increasing=dict(marker_color=BLUE), decreasing=dict(marker_color=RED),
        totals=dict(marker_color=BLUE if r.cm >= 0 else RED), connector=dict(line=dict(color=GRAY))))
    fig.update_layout(title=f"₹ per order · {band_pick}")
    a.plotly_chart(style(fig, 380), width="stretch")
    show = ue.copy()
    for col in ["net_revenue", "rider", "packaging", "store", "cm"]:
        show[col] = show[col].map(lambda v: inr(v, 2))
    show["cm_total"] = show["cm_total"].map(lakh)
    b.markdown("**By hour band**")
    b.dataframe(show, hide_index=True, width="stretch")

    cb = q(f"""SELECT city, CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band, count(*) AS orders,
                      avg(contribution_margin) AS cm FROM order_margin WHERE {W} GROUP BY 1, 2""")
    a, b = st.columns(2)
    fig = go.Figure()
    for band, col in [("Day", ORANGE), ("Night", BLUE)]:
        d = cb[cb.band == band].set_index("city").reindex([c for c in CITIES if c in sel_cities])
        fig.add_bar(x=d.index, y=d.cm, name=band, marker_color=col,
                    hovertemplate="%{x}<br>" + band + " margin ₹%{y:.2f}/order<extra></extra>")
    fig.update_layout(title="Margin per order by city", barmode="group")
    a.plotly_chart(style(fig), width="stretch")
    dens = load_csv("density_by_city.csv")
    fig = go.Figure(go.Bar(y=dens.city, x=dens.orders_per_store_night, orientation="h",
                           marker_color=[CITY_COL[c] for c in dens.city],
                           hovertemplate="%{y}: %{x} orders per store-night<extra></extra>"))
    fig.add_vline(x=dens.breakeven_orders_fee25.mean(), line_dash="dash",
                  annotation_text=f"break-even ₹25 fee ≈ {dens.breakeven_orders_fee25.mean():.0f}")
    fig.add_vline(x=dens.breakeven_orders_free.mean(), line_dash="dot",
                  annotation_text=f"free delivery ≈ {dens.breakeven_orders_free.mean():.0f}", annotation_position="bottom right")
    fig.update_layout(title="Night orders per store-night vs break-even (since launch)")
    b.plotly_chart(style(fig), width="stretch")
    st.caption("Sensitivity: the cost sheet doesn't say how refunds hit margin. If the refunded amount also loses its 22% goods "
               "margin, night margin is about -₹24.4 per order; if a refund is a full cash loss, about -₹34. The decision doesn't change.")
    q6b = pd.read_csv(OUT / "questions" / "Q6b.csv")
    st.dataframe(q6b, hide_index=True)

# ---------- Experiment ----------
with tabs[2]:
    st.markdown("Randomised test: all 42,000 customers assigned on 28 Sep. **Free delivery** pays ₹0 at night; **control** pays ₹25. "
                "Day fees are ₹15 for both. This tab uses every assigned user (filters above don't apply), so the comparison stays randomised.")
    summ = json.loads((OUT / "experiment_summary.json").read_text())
    eff = load_csv("experiment_effects.csv")
    c = st.columns(4)
    c[0].metric("Users (free / control)", f"{summ['srm']['treatment']:,} / {summ['srm']['control']:,}",
                help=f"Sample-ratio check p = {summ['srm']['chi2_p']}")
    row = eff[eff.metric.str.startswith("Night orders per user (8")].iloc[0]
    c[1].metric("Night orders per user", f"{row.free_delivery:.3f} vs {row.control:.3f}", f"+{row.rel_lift_pct:.1f}%")
    c[2].metric("Lift week 1 → week 8", f"{summ['novelty']['lift_weeks_1_2_per_100']:.1f} → {summ['novelty']['lift_weeks_7_8_per_100']:.1f}",
                help="Extra night orders per 100 users, average of weeks 1-2 vs 7-8")
    row = eff[eff.metric.str.startswith("Total margin per user")].iloc[0]
    c[3].metric("Total margin per user", inr(row["diff"], 2), help=f"95% CI {inr(row.ci_low, 2)} to {inr(row.ci_high, 2)}",
                delta_color="inverse")
    wl = load_csv("experiment_weekly_lift.csv")
    a, b = st.columns([1.2, 1])
    fig = go.Figure()
    fig.add_scatter(x=list(wl.post_week) + list(wl.post_week[::-1]), y=list(wl.ci_high) + list(wl.ci_low[::-1]),
                    fill="toself", fillcolor="rgba(37,125,224,0.15)", line=dict(width=0), name="95% CI", hoverinfo="skip")
    fig.add_scatter(x=wl.post_week, y=wl.lift_per_100, mode="lines+markers", line=dict(color=BLUE, width=2), name="Lift",
                    customdata=wl.rel_lift_pct, hovertemplate="Week %{x}<br>+%{y:.2f} per 100 users (%{customdata:+.1f}%)<extra></extra>")
    fig.add_hline(y=0, line_color=GRAY)
    fig.update_layout(title="Extra night orders per 100 users, by week since launch", xaxis_title="Week since launch")
    a.plotly_chart(style(fig, 380), width="stretch")
    b.markdown("**Is it a habit?**")
    b.markdown(f"- Lift falls **{abs(summ['novelty']['rel_lift_slope_pct_points_per_week'])} points a week** "
               f"(p = {summ['novelty']['rel_lift_slope_p']}); the trend reaches zero around week {summ['novelty']['projected_week_lift_hits_zero']}.\n"
               f"- Free delivery did **not** get more people to try nights (conversion p = {eff.iloc[0]['p']:.2f}).\n"
               f"- Of week-1 night users, **{summ['habit']['still_ordering_weeks_7_8_pct']['free_delivery']}%** (free) vs "
               f"**{summ['habit']['still_ordering_weeks_7_8_pct']['control']}%** (control) still ordered at night in weeks 7-8 (p = {summ['habit']['p']}).\n"
               f"- Minimum detectable effect on night orders per user: {summ['power']['mde_rel_pct']}%, so the test had power.")
    st.markdown("**Effects with 95% confidence intervals** (Welch t-tests for per-user means, customer-level bootstrap for "
                "per-order ratios, CUPED on pre-launch orders, Holm correction across all metrics)")
    st.dataframe(eff, hide_index=True, width="stretch")
    a, b = st.columns(2)
    a.markdown("**Randomisation balance (pre-launch weeks 1-8)**")
    a.dataframe(load_csv("experiment_balance.csv"), hide_index=True, width="stretch")
    b.markdown("**Who responds? Lift by segment**")
    het = load_csv("experiment_heterogeneity.csv")
    b.dataframe(het, hide_index=True, width="stretch")
    st.caption("Segments differ in size of lift, but no interaction test is significant at 5%, so the same policy fits every segment.")

# ---------- Drill-down ----------
with tabs[3]:
    level = st.radio("Drill from", ["City", "Store", "Hour"], horizontal=True)
    if level == "City":
        dd = q(f"""SELECT city, count(*) AS orders, round(avg(gmv), 2) AS aov,
                          round(100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct,
                          round(avg(contribution_margin), 2) AS cm_per_order, round(sum(contribution_margin)) AS cm_total
                   FROM order_margin WHERE {W} GROUP BY 1 ORDER BY cm_per_order""")
    elif level == "Store":
        city_pick = st.selectbox("City", sel_cities)
        dd = q(f"""SELECT o.store_id, s.night_enabled, count(*) AS orders, round(avg(gmv), 2) AS aov,
                          round(100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct,
                          round(avg(contribution_margin), 2) AS cm_per_order, round(sum(contribution_margin)) AS cm_total
                   FROM (SELECT * FROM order_margin WHERE {W}) o JOIN stores s USING (store_id) WHERE o.city = '{city_pick}'
                   GROUP BY 1, 2 ORDER BY 1""")
    else:
        dd = q(f"""SELECT hour_ist AS hour, count(*) AS orders, round(avg(gmv), 2) AS aov,
                          round(100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct,
                          round(avg(contribution_margin), 2) AS cm_per_order, round(sum(contribution_margin)) AS cm_total
                   FROM order_margin WHERE {W} GROUP BY 1 ORDER BY 1""")
    xcol = dd.columns[0]
    fig = go.Figure(go.Bar(x=dd[xcol].astype(str), y=dd.cm_per_order,
                           marker_color=[BLUE if v >= 0 else RED for v in dd.cm_per_order],
                           customdata=dd.orders, hovertemplate="%{x}<br>Margin ₹%{y:.2f}/order<br>%{customdata:,} orders<extra></extra>"))
    fig.update_layout(title=f"Margin per order by {level.lower()}")
    st.plotly_chart(style(fig), width="stretch")
    st.dataframe(dd, hide_index=True, width="stretch")
    st.download_button("Download this table (CSV)", dd.to_csv(index=False), f"zippto_{level.lower()}.csv")

# ---------- Policy simulator ----------
with tabs[4]:
    st.markdown("Night P&L per 8 weeks for a policy applied to **everyone**. Orders per user come from the randomised groups; "
                "store count changes fixed cost. Move the sliders to test the CFO's options.")
    rates = q("""WITH u AS (SELECT city, experiment_group, count(*) AS users FROM experiment GROUP BY 1, 2),
                 n AS (SELECT city, experiment_group, count(*) AS orders, avg(margin_before_store_cost) AS vm
                       FROM order_margin WHERE is_night AND since_launch GROUP BY 1, 2)
                 SELECT u.city, u.experiment_group, u.users, n.orders / u.users AS opu, n.vm FROM u JOIN n USING (city, experiment_group)""")
    users = rates.groupby("city").users.sum()
    nights = int(q("SELECT count(DISTINCT night_date) AS n FROM store_night_cost").iloc[0]["n"])
    a, b, c = st.columns(3)
    fee = a.radio("Night fee", ["₹25 (tested)", "Free delivery (tested)"])
    fades = b.toggle("Free-delivery lift fades to zero (weeks 7-8 evidence)", value=True)
    keep = c.slider("Demand kept when a city loses stores (%)", 60, 100, 100,
                    help="100% = customers still order when the nearest night store is further away. Lower it to stress-test.")
    sc = st.columns(4)
    stores = {city: sc[i].slider(f"{city} night stores", 1, 4, {"Bengaluru": 4, "Mumbai": 3, "Gurugram": 2, "Hyderabad": 2}[city])
              for i, city in enumerate(CITIES)}
    rows = []
    for city in CITIES:
        r = rates[rates.city == city].set_index("experiment_group")
        grp = "control" if fee.startswith("₹25") else "free_delivery"
        opu = r.loc["control", "opu"] if (grp == "free_delivery" and fades) else r.loc[grp, "opu"]
        cut_share = (4 - stores[city]) / 4
        orders = opu * users[city] * (1 - (1 - keep / 100) * (cut_share > 0))
        vm = r.loc[grp, "vm"]
        pnl = orders * vm - stores[city] * nights * 2300
        rows.append(dict(city=city, stores=stores[city], night_orders=round(orders), orders_per_store_night=round(orders / (stores[city] * nights), 1),
                         margin_before_store_cost=round(vm, 2), breakeven_density=round(2300 / vm, 1), night_pnl_8w=round(pnl)))
    sim = pd.DataFrame(rows)
    actual = load_csv("policy_by_city.csv").actual_night_pnl_8w.sum()
    m = st.columns(3)
    m[0].metric("Night P&L per 8 weeks (simulated)", lakh(sim.night_pnl_8w.sum()), lakh(sim.night_pnl_8w.sum() - actual) + " vs today")
    m[1].metric("Today (actual)", lakh(actual))
    m[2].metric("Per year at this rate", lakh(sim.night_pnl_8w.sum() * 52 / 8))
    fig = go.Figure(go.Bar(x=sim.city, y=sim.night_pnl_8w / 1e5, marker_color=[BLUE if v >= 0 else RED for v in sim.night_pnl_8w],
                           customdata=sim.orders_per_store_night,
                           hovertemplate="%{x}<br>₹%{y:.2f} lakh per 8 weeks<br>%{customdata} orders per store-night<extra></extra>"))
    fig.update_layout(title="Night P&L per city (₹ lakh per 8 weeks)")
    st.plotly_chart(style(fig, 320), width="stretch")
    st.dataframe(sim, hide_index=True, width="stretch")

# ---------- 12 questions ----------
with tabs[5]:
    ans = json.loads((OUT / "answers_12.json").read_text())
    st.markdown("Every answer is produced by the query shown, from `sql/05_questions.sql`, on cleaned, delivered orders.")
    st.dataframe(pd.DataFrame([{"#": a["id"], "Question": a["question"], "Answer": a["answer"]} for a in ans if a["id"] != "Q6b"]),
                 hide_index=True, width="stretch")
    for a in ans:
        with st.expander(f"{a['id']} · {a['question']}"):
            st.code(a["sql"], language="sql")
            st.dataframe(pd.read_csv(OUT / "questions" / f"{a['id']}.csv"), hide_index=True)

# ---------- Data quality ----------
with tabs[6]:
    rec = load_csv("reconciliation.csv")
    c = st.columns(len(rec))
    for i, r in rec.iterrows():
        c[i].metric(r.label.strip(), f"{r.rows:,}")
    st.markdown("**Every issue found, with rows affected and the fix** (`sql/04_data_quality.sql`)")
    st.dataframe(load_csv("dq_log.csv"), hide_index=True, width="stretch")
    st.markdown("**Independent check:** the cleaning and margin logic re-written in pandas, without SQL, gives the same numbers.")
    st.dataframe(load_csv("validation_pandas_vs_sql.csv"), hide_index=True)

# ---------- Forecast & bonus ----------
with tabs[7]:
    fc = load_csv("bonus_forecast_daily.csv")
    city_fc = st.selectbox("Forecast for", ["All cities"] + CITIES)
    hist = q(f"""SELECT order_date AS date, count(*) AS n FROM order_margin WHERE is_night
                 {"" if city_fc == "All cities" else f"AND city = '{city_fc}'"} GROUP BY 1 ORDER BY 1""")
    f = fc[fc.city == city_fc]
    fig = go.Figure()
    fig.add_scatter(x=hist.date, y=hist.n, name="Actual", line=dict(color=BLUE, width=2))
    fig.add_scatter(x=list(f.date) + list(f.date[::-1]), y=list(f.high_80) + list(f.low_80[::-1]), fill="toself",
                    fillcolor="rgba(37,125,224,0.15)", line=dict(width=0), name="80% band", hoverinfo="skip")
    fig.add_scatter(x=f.date, y=f.forecast, name=f"Forecast ({f.model.iloc[0]})", line=dict(color=BLUE, dash="dash"))
    fig.update_layout(title="Night orders per night, with a 4-week forecast")
    st.plotly_chart(style(fig), width="stretch")
    a, b = st.columns(2)
    a.markdown("**Backtest on the last 14 nights (MAPE %)** — each city uses its best model")
    a.dataframe(load_csv("bonus_forecast_backtest.csv").pivot(index="city", columns="model", values="mape_pct"), width="stretch")
    b.markdown("**Do night users order more by day?** Change in day orders per week, before vs after launch, compared with never-night users")
    b.dataframe(load_csv("bonus_night_users_day_orders.csv"), hide_index=True, width="stretch")
    a, b = st.columns(2)
    a.markdown("**NIGHT15 promo at night**")
    a.dataframe(load_csv("bonus_night_promo.csv"), hide_index=True, width="stretch")
    b.markdown("**Night hour profile**")
    b.dataframe(load_csv("bonus_night_hours.csv"), hide_index=True, width="stretch")

# ---------- Ask the data ----------
with tabs[8]:
    con, sch = warehouse()
    mode = "Claude (text-to-SQL)" if llm.available() else "Offline semantic engine"
    st.markdown(f"Ask a question in plain English. **Engine: {mode}.** Every answer shows the SQL it ran, and the SQL is "
                "checked first: one read-only SELECT, known tables only, no file access, row cap.")
    if not llm.available():
        st.caption("Add ANTHROPIC_API_KEY as a Streamlit secret to switch on Claude. The offline engine answers questions "
                   "about orders, net GMV, AOV, on-time, margin, refunds, repeat rate, cancel rate, density and experiment lift.")
    examples = ["Which city has the most negative margin per night order?", "On-time % for night vs day since launch",
                "Night orders per assigned user in free delivery vs control", "Refund rate by hour band",
                "Night repeat rate in Hyderabad", "Night orders per store-night by city"]
    ex = st.pills("Try one", examples) if hasattr(st, "pills") else None
    question = st.text_input("Your question", value=ex or "", placeholder="e.g. AOV of night orders by city since launch")
    if question:
        with st.spinner("Working it out…"):
            res = ask_engine.ask(question, con, sch)
        if res.get("fallback_reason"):
            st.warning(f"Claude wasn't available ({res['fallback_reason']}), so the offline engine answered.")
        if not res.get("ok"):
            st.error(res.get("message", "Couldn't answer that."))
        else:
            st.markdown(res["answer"])
            if res.get("ungrounded_numbers"):
                st.warning(f"Check: these numbers in the written answer are not in the result table: {res['ungrounded_numbers']}")
            if res.get("assumptions"):
                st.caption("Assumptions: " + " · ".join(res["assumptions"]))
            st.dataframe(res["df"], hide_index=True, width="stretch")
            with st.expander("SQL that produced this"):
                st.code(res["sql"], language="sql")
    st.divider()
    st.markdown("**AI CFO brief** — Claude writes a 120-word brief from the fact sheet, and any number not in the fact sheet is flagged.")
    if st.button("Write the brief", disabled=not llm.available()):
        try:
            text, extra, meta = insights.ai_brief()
            st.success(text)
            st.caption("Every number traced to the fact sheet." if not extra else f"Numbers not found in the fact sheet: {extra}")
        except Exception as e:
            st.error(str(e))
    with st.expander("Fact sheet the AI is allowed to use"):
        st.json(insights.facts())
    ev = OUT / "ask_eval_results.csv"
    if ev.exists():
        e = pd.read_csv(ev)
        st.caption(f"Accuracy check: the offline engine answers {int(e[e.route == 'offline']['pass'].sum())} of "
                   f"{int((e.route == 'offline').sum())} test questions correctly (tests/ask_eval.json).")
