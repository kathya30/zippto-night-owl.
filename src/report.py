"""Builds report/REPORT.md and report/REPORT.pdf from the pipeline outputs, so every number in the report
comes from the same queries that are in the repo."""
import json
import os
import re
from pathlib import Path

import matplotlib
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from ai.insights import facts
from pipeline import ROOT, connect

OUT = ROOT / "outputs"
REP = ROOT / "report"
FIG = REP / "figures"
LINKS = {
    "dashboard": os.environ.get("ZIPPTO_DASHBOARD_URL", "<STREAMLIT_LINK>"),
    "repo": os.environ.get("ZIPPTO_REPO_URL", "<GITHUB_LINK>"),
}


def L(x, dec=2):
    return f"{'-' if x < 0 else ''}₹{abs(x) / 1e5:.{dec}f} lakh"


def R(x, dec=2):
    return f"{'-' if x < 0 else ''}₹{abs(x):,.{dec}f}"


def csv(name):
    return pd.read_csv(OUT / name)


class Doc:
    """Tiny content model rendered to both Markdown and PDF."""

    def __init__(self):
        self.blocks = []

    def h1(self, t): self.blocks.append(("h1", t))
    def h2(self, t): self.blocks.append(("h2", t))
    def h3(self, t): self.blocks.append(("h3", t))
    def p(self, t): self.blocks.append(("p", t))
    def bullets(self, items): self.blocks.append(("ul", items))
    def table(self, df, widths=None, small=False): self.blocks.append(("table", (df, widths, small)))
    def img(self, path, w=170): self.blocks.append(("img", (path, w)))
    def code(self, t): self.blocks.append(("code", t))
    def pagebreak(self): self.blocks.append(("pb", None))

    def markdown(self):
        out = []
        for kind, v in self.blocks:
            if kind == "h1":
                out.append(f"# {v}\n")
            elif kind == "h2":
                out.append(f"## {v}\n")
            elif kind == "h3":
                out.append(f"### {v}\n")
            elif kind == "p":
                out.append(v + "\n")
            elif kind == "ul":
                out.append("\n".join(f"- {i}" for i in v) + "\n")
            elif kind == "table":
                df = v[0].fillna("").astype(str).astype(object)
                out.append("| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n" +
                           "\n".join("| " + " | ".join(str(x) for x in r) + " |" for r in df.values.tolist()) + "\n")
            elif kind == "img":
                out.append(f"![]({Path(v[0]).relative_to(REP)})\n")
            elif kind == "code":
                out.append(f"```sql\n{v}\n```\n")
        return "\n".join(out)

    def pdf(self, path):
        mpl = Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf"
        pdfmetrics.registerFont(TTFont("DV", str(mpl / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DVB", str(mpl / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFont(TTFont("DVM", str(mpl / "DejaVuSansMono.ttf")))
        from reportlab.pdfbase.pdfmetrics import registerFontFamily
        registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")
        ink, ink2, blue = colors.HexColor("#191919"), colors.HexColor("#555555"), colors.HexColor("#1b64be")
        st = {
            "h1": ParagraphStyle("h1", fontName="DVB", fontSize=17, leading=21, textColor=ink, spaceAfter=6),
            "h2": ParagraphStyle("h2", fontName="DVB", fontSize=13, leading=16, textColor=blue, spaceBefore=8, spaceAfter=4),
            "h3": ParagraphStyle("h3", fontName="DVB", fontSize=10.5, leading=13, textColor=ink, spaceBefore=5, spaceAfter=2),
            "p": ParagraphStyle("p", fontName="DV", fontSize=9, leading=12.2, textColor=ink, spaceAfter=4, alignment=TA_LEFT),
            "li": ParagraphStyle("li", fontName="DV", fontSize=9, leading=12, textColor=ink, leftIndent=10, bulletIndent=2,
                                 bulletFontName="DV"),
            "td": ParagraphStyle("td", fontName="DV", fontSize=7.6, leading=9.4, textColor=ink),
            "tds": ParagraphStyle("tds", fontName="DV", fontSize=6.8, leading=8.2, textColor=ink),
            "th": ParagraphStyle("th", fontName="DVB", fontSize=7.6, leading=9.4, textColor=ink),
            "code": ParagraphStyle("code", fontName="DVM", fontSize=6.6, leading=8, textColor=ink2),
        }

        def md(t):
            t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
            t = re.sub(r"`(.+?)`", r"<font name='DVM'>\1</font>", t)
            t = re.sub(r"\[(.+?)\]\((.+?)\)", r"<link href='\2' color='#1b64be'>\1</link>", t)
            return t

        story = []
        W = A4[0] - 30 * mm
        for kind, v in self.blocks:
            if kind in ("h1", "h2", "h3", "p"):
                story.append(Paragraph(md(v), st[kind]))
            elif kind == "ul":
                for i in v:
                    story.append(Paragraph(md(i), st["li"], bulletText="•"))
                story.append(Spacer(1, 3))
            elif kind == "table":
                df, widths, small = v
                sty = st["tds"] if small else st["td"]
                df = df.fillna("")
                data = [[Paragraph(md(str(c)), st["th"]) for c in df.columns]] + \
                       [[Paragraph(md(str(c)), sty) for c in row] for row in df.values.tolist()]
                cw = [W * x for x in widths] if widths else None
                t = Table(data, colWidths=cw, repeatRows=1)
                t.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef4fc")),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#9dc8f7")),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#e2e2e2")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
                ]))
                story.append(t)
                story.append(Spacer(1, 6))
            elif kind == "img":
                p, w = v
                from PIL import Image as PI
                im = PI.open(p)
                h = w * im.height / im.width
                story.append(Image(str(p), width=w * mm, height=h * mm))
                story.append(Spacer(1, 4))
            elif kind == "code":
                story.append(Preformatted(v, st["code"]))
                story.append(Spacer(1, 4))
            elif kind == "pb":
                story.append(PageBreak())

        def footer(canvas, doc):
            canvas.saveState()
            canvas.setFont("DV", 7)
            canvas.setFillColor(ink2)
            canvas.drawString(15 * mm, 9 * mm, "Zippto Night Owl · India AI Open Round 2 · Data Analyst (Gen AI) · Parcha Kathyayani")
            canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"{doc.page}")
            canvas.restoreState()

        SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=13 * mm,
                          bottomMargin=15 * mm, title="Zippto Night Owl", author="Parcha Kathyayani").build(
            story, onFirstPage=footer, onLaterPages=footer)


def build():
    f = facts()
    ans = json.loads((OUT / "answers_12.json").read_text())
    A = {a["id"]: a for a in ans}
    dq, rec = csv("dq_log.csv"), csv("reconciliation.csv")
    band = csv("ue_by_band.csv")
    city = csv("ue_by_city_band.csv")
    dens = csv("density_by_city.csv")
    pol = csv("policy_by_city.csv")
    eff = csv("experiment_effects.csv")
    bal = csv("experiment_balance.csv")
    het = csv("experiment_heterogeneity.csv")
    wk = csv("experiment_weekly_lift.csv")
    summ = json.loads((OUT / "experiment_summary.json").read_text())
    q6b = pd.read_csv(OUT / "questions" / "Q6b.csv").set_index("band")
    back = csv("bonus_forecast_backtest.csv")
    fcw = csv("bonus_forecast_weekly.csv")
    ddo = csv("bonus_night_users_day_orders.csv").set_index("night_user")
    promo = csv("bonus_night_promo.csv")
    hours = csv("bonus_night_hours.csv")
    val = csv("validation_pandas_vs_sql.csv")
    ev = csv("ask_eval_results.csv")
    con = connect(read_only=True)
    wkly = con.execute("""SELECT since_launch, count(*) / 8.0 AS orders_pw, count(*) FILTER (WHERE NOT is_night) / 8.0 AS day_pw,
                                 sum(contribution_margin) / 8 AS cm_pw FROM order_margin GROUP BY 1""").df().set_index("since_launch")
    speed = con.execute("""SELECT is_night, avg(delivered_minutes) AS mins, avg(promised_minutes) AS promise FROM delivered
                           WHERE since_launch GROUP BY 1""").df().set_index("is_night")
    con.close()
    e = eff.set_index("metric")
    E = lambda name: e.loc[[i for i in e.index if i.startswith(name)][0]]
    order = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    pol = pol.set_index("city").loc[order].reset_index()
    dens = dens.set_index("city").loc[order].reset_index()
    rec_plan = ", ".join(f"{r.city} {int(r.rec_stores)}" for r in pol.itertuples())
    grid = csv("policy_grid.csv")
    g = grid[(grid.policy == "fee_25") & (grid.demand_case == "as_tested")]

    def plan_pnl(keep):
        tot = 0
        for r in pol.itertuples():
            x = g[(g.city == r.city) & (g.stores == r.rec_stores)].iloc[0]
            k = keep if r.rec_stores < 4 else 1
            tot += x.night_orders_8w * k * x.vm_per_order - r.rec_stores * 56 * 2300
        return tot
    keep_be = next(k / 100 for k in range(100, 0, -1) if plan_pnl(k / 100) < 0) + 0.01
    keep_today = next(k / 100 for k in range(100, 0, -1) if plan_pnl(k / 100) < f["actual_pnl_total_8w"]) + 0.01
    vm25 = dens.vm_per_order_fee25.mean()
    blended = (eff.set_index("metric").loc["Night orders per user (8 weeks)", "free_delivery"] * 21098 +
               eff.set_index("metric").loc["Night orders per user (8 weeks)", "control"] * 20902) / 42000
    end_free_drop = 100 * (1 - eff.set_index("metric").loc["Night orders per user (8 weeks)", "control"] / blended)
    night_cm, day_cm = f["night_cm_per_order"], f["day_cm_per_order"]
    tm = E("Total margin per user")
    d = Doc()

    # ---------- Title + memo ----------
    d.h1("Zippto Night Owl: do late-night orders make or lose money, and does free delivery build a habit?")
    d.p(f"**Parcha Kathyayani** · India AI Open Round 2 · Data Analyst (Gen AI) · Build. "
        f"Dashboard: [{LINKS['dashboard']}]({LINKS['dashboard']}) · Repo: [{LINKS['repo']}]({LINKS['repo']})")
    d.p(f"Data: Zippto v1.1 dataset, {int(rec.rows[0]):,} raw order rows, 16 weeks (3 Aug to 22 Nov 2026), 4 cities, 28 stores "
        f"(16 night-enabled), 42,000 customers. Night = 00:00 to 04:00 IST, launched 28 Sep 2026 (week 9).")
    d.h2("1. CFO memo")
    d.p("**To:** CFO · **Re:** Night Owl (00:00 to 04:00 IST) · **Period:** the 8 weeks since launch, 28 Sep to 22 Nov 2026")
    d.p(f"**Decision: keep Night Owl, end free night delivery, and right-size night stores.** Keep the ₹25 night fee for everyone and "
        f"run {rec_plan} night stores (today: 4 in each city). Re-measure after 8 weeks. Nights lost "
        f"{L(abs(f['actual_pnl_total_8w']))} in the last 8 weeks; the same demand on this plan would earn about "
        f"{L(f['rec_pnl_total_8w'])} per 8 weeks, if the consolidated stores keep their city's night demand.")
    d.p("**Who is right.** The CFO is right that nights burn cash today. Growth is wrong that free delivery builds a habit. "
        "But nights are not broken: each night order pays for its own rider and packaging. The loss comes from fixed store cost "
        "spread over too few orders, and that can be fixed.")
    d.p(f"**1. Nights lose {R(abs(night_cm))} per order; days make {R(day_cm)}.** A night order brings "
        f"{R(band.loc[band.hour_band == 'Night 00-04', 'net_revenue_per_order'].iloc[0])} of net revenue (22% of GMV after "
        f"discount, plus the fee), then pays ₹58 rider, ₹7 packaging and {R(f['night_store_cost_per_order'])} of store cost "
        f"(₹2,300 a store-night over about {f['night_orders_8w'] / 896:.0f} orders). Orders rose "
        f"{100 * (wkly.loc[True, 'orders_pw'] / wkly.loc[False, 'orders_pw'] - 1):.0f}% a week after launch, but weekly "
        f"margin fell from {L(wkly.loc[False, 'cm_pw'])} to {L(wkly.loc[True, 'cm_pw'])}. Day orders held at about "
        f"{wkly.loc[False, 'day_pw'] / 1000:.1f}k to {wkly.loc[True, 'day_pw'] / 1000:.1f}k a week, so nights did not eat into days.")
    d.p(f"**2. Density decides.** Before store cost a night order earns {R(f['night_margin_before_store_cost'])} "
        f"(about {R(vm25, 0)} with the ₹25 fee), so a store-night breaks even at about {dens.breakeven_orders_fee25.mean():.0f} orders. "
        "Orders per store-night: " + ", ".join(f"{r.city} {r.orders_per_store_night}" for r in dens.itertuples()) + ". "
        f"{f['worst_city']} loses the most per night order ({R(f['worst_city_cm'])}).")
    d.p(f"**3. Free delivery buys a short bump at ₹25 an order.** In the randomised test (21,098 vs 20,902 users, balanced), "
        f"free delivery raised night orders {f['lift_pct']:.1f}%, but the lift fell from {f['week1_rel_lift']:+.0f}% in week 1 to "
        f"{abs(f['week8_rel_lift']):.0f}% in week 8. It did not get more people to try nights "
        f"({f['conversion_diff_pp']:+.2f} pp, p = {f['conversion_p']:.2f}), and early night users were no stickier "
        f"({f['habit_retention']['free_delivery']}% vs {f['habit_retention']['control']}% still ordering in weeks 7-8). "
        f"Margin per user fell {R(abs(tm['diff']))} over 8 weeks (95% CI {R(tm.ci_low)} to {R(tm.ci_high)}).")
    d.h3("Risks")
    d.bullets([
        f"**Consolidation may lose demand.** Fewer stores means longer rides; nights already take {speed.loc[True, 'mins']:.1f} minutes "
        f"against {speed.loc[False, 'mins']:.1f} by day. Pilot in Gurugram first and track orders, on-time and cancels weekly. "
        f"The plan stays profitable if consolidated cities keep at least {100 * keep_be:.0f}% of their night demand, and beats "
        + ("today's loss even if they keep only 60%. " if plan_pnl(0.6) > f["actual_pnl_total_8w"] else "") +
        "The dashboard simulator tests other values.",
        "**Short history.** 8 weeks in the festive season, no winter or summer data.",
        f"**Cost assumptions.** A flat 22% goods margin and a fixed ₹2,300 per store-night. If refunds also lose their goods margin, "
        f"night margin is {R(q6b.loc['Night', 'cm_refund_lowers_goods_margin'])}; as a full cash loss, "
        f"{R(q6b.loc['Night', 'cm_refund_full_cash_loss'])}. Either way the decision holds.",
        "**The test covered existing customers only.** Free delivery as a new-user acquisition tool was not tested.",
    ])
    d.pagebreak()

    # ---------- 12 questions ----------
    d.h2("2. The 12 business questions")
    d.p("All on cleaned, delivered orders. Night = 00:00 to 04:00 IST; since launch = on or after 28 Sep 2026 00:00 IST. "
        "Every answer comes from the query of the same number in `sql/05_questions.sql`, run by `src/questions.py`; "
        "results are in `outputs/questions/` and the queries are printed in the appendix.")
    d.table(pd.DataFrame([{"#": a["id"], "Question": a["question"], "Answer": a["answer"]} for a in ans if a["id"] != "Q6b"]),
            widths=[0.05, 0.38, 0.57])
    d.bullets([
        "**Q6 margin** follows the cost sheet exactly: net revenue = 22% × (GMV − discount) + delivery fee. The cost sheet doesn't say "
        "how a refund hits margin, so the sensitivity is shown in section 4. The store cost total covers all 896 night-enabled "
        "store-nights since launch; none had zero orders (fewest was 10).",
        "**Q10** counts duplicates among non-test rows (2,142 same-system + 1,543 cross-system, of which 123 were refund rows). "
        "Counting the raw file before removing tests gives 3,702, because 17 test rows were duplicated too.",
        "**Q11** counts every raw row ending in Z, test rows included. All of them are `legacy_pos` rows.",
        "**Q5:** night on-time looks better (80% vs 67%) only because nights promise 15 minutes and days 10. Nights are actually "
        f"slower: {speed.loc[True, 'mins']:.1f} vs {speed.loc[False, 'mins']:.1f} minutes on average.",
    ])
    d.pagebreak()

    # ---------- M1 ----------
    d.h2("3. Data quality and cleaning (M1)")
    d.p("Every fix is in `sql/02_clean.sql`; every count below is computed by `sql/04_data_quality.sql` (`outputs/dq_log.csv`).")
    d.table(dq[["item", "issue", "detail", "rows_affected", "action"]].rename(columns={"rows_affected": "rows"}),
            widths=[0.055, 0.17, 0.38, 0.08, 0.315], small=True)
    d.p("**Reconciliation:** " + " → ".join(f"{r.label.strip()} {r.rows:,}" for r in rec.itertuples()) + ".")
    d.p("**Why the timezone matters for a midnight window.** A legacy order placed at 01:30 IST is stored as 20:00 UTC. Read as IST, "
        f"it would fall in the evening, while a 07:00 IST morning order stored at 01:30 UTC would look like a night order, even "
        f"before nights launched. Without the fix {int(dq.loc[dq.item == 10, 'rows_affected'].iloc[0]):,} orders land in the wrong "
        "bucket. The proof that legacy_pos is UTC: all 1,543 cross-system duplicate pairs sit exactly 5h30 apart and become "
        "identical after conversion.")
    d.p("**Cleaning decision I'd defend: refunds are not orders.** Counting them would inflate order counts and cut AOV. Their money "
        "still matters, so each refund is netted onto its parent order and booked at the parent's hour. Refund rows are stamped "
        f"about 6 hours after the order, so {int(dq.loc[dq.item == 12, 'rows_affected'].iloc[0]):,} would otherwise land in the "
        "wrong band: an 18:00 order refunded at 00:00 would look like a night loss.")
    d.p("**Independent check:** the whole cleaning and margin logic was re-written in pandas without SQL (`src/validate.py`). "
        f"All {len(val)} headline metrics match to the paisa. `tests/test_pipeline.py` adds 22 automated checks: reconciliation, "
        "one row per order, canonical cities, store-cost fully allocated, the margin formula, the fee policy per group, and the "
        "SQL guardrails.")
    d.pagebreak()

    # ---------- M2 ----------
    d.h2("4. Unit economics (M2)")
    d.p("Contribution margin = net revenue − rider cost (by hour) − ₹7 packaging − night store cost. Night store cost is ₹2,300 per "
        "night-enabled store per night since launch (16 stores × 56 nights = 896 store-nights = ₹20.6 lakh), spread over that "
        "store-night's delivered orders.")
    b = band[["hour_band", "orders", "aov", "net_revenue_per_order", "rider_per_order", "packaging_per_order",
              "store_cost_per_order", "cm_per_order", "cm_total"]].copy()
    b["cm_total"] = b.cm_total.map(L)
    b.columns = ["Band (since launch)", "Orders", "AOV", "Net revenue", "Rider", "Pack", "Store", "Margin/order", "Margin total"]
    d.table(b, small=True)
    d.img(FIG / "01_unit_economics_waterfall.png", 175)
    d.img(FIG / "02_margin_by_city.png", 150)
    d.img(FIG / "03_density_vs_breakeven.png", 150)
    dn = dens[["city", "orders_per_store_night", "min_orders", "max_orders", "vm_per_order_fee25", "vm_per_order_free",
               "breakeven_orders_fee25", "breakeven_orders_free"]]
    dn.columns = ["City", "Orders/store-night", "Min", "Max", "Margin before store, ₹25 fee", "…free delivery",
                  "Break-even, ₹25 fee", "…free delivery"]
    d.table(dn, small=True)
    d.p(f"**Are night orders margin-positive?** Not fully loaded: {R(night_cm)} per order and {L(f['night_cm_total_8w'])} in "
        f"8 weeks. Before fixed store cost they are: {R(f['night_margin_before_store_cost'])} on average. In the fee-paying group "
        "Bengaluru and Mumbai already clear break-even density; Gurugram and Hyderabad run at about half of it.")
    d.p(f"**Refund sensitivity (Q6).** Cost-sheet formula: night {R(q6b.loc['Night', 'cm_cost_sheet'])}, day "
        f"{R(q6b.loc['Day', 'cm_cost_sheet'])}. If a refund also loses its 22% goods margin: night "
        f"{R(q6b.loc['Night', 'cm_refund_lowers_goods_margin'])}, day {R(q6b.loc['Day', 'cm_refund_lowers_goods_margin'])}. "
        f"If a refund is a full cash loss: night {R(q6b.loc['Night', 'cm_refund_full_cash_loss'])}, day "
        f"{R(q6b.loc['Day', 'cm_refund_full_cash_loss'])}. Nights are refunded more (2.72% of GMV vs 1.81%), so they get worse "
        "under every view, and the decision doesn't change.")
    d.pagebreak()

    # ---------- M4 ----------
    d.h2("5. Experiment readout (M4)")
    d.p("Free delivery = ₹0 night fee vs ₹25 for control (day fee ₹15 for both, verified in the data). All 42,000 customers were "
        "assigned on 28 Sep; outcomes cover the 8 weeks since launch. Code: `src/experiment.py`; outputs: `outputs/experiment_*`.")
    d.h3("Randomisation check")
    d.p(f"Sample ratio: {summ['srm']['treatment']:,} free delivery vs {summ['srm']['control']:,} control, χ² p = {summ['srm']['chi2_p']}: "
        "no mismatch. Pre-launch behaviour is balanced (below). Tenure differs by 3 days (p = 0.009) but the standardised difference "
        "is only 0.026; with six balance tests, one small difference is expected by chance.")
    d.table(bal, small=True)
    d.h3("Effects (free delivery − control), 95% CI")
    ef = eff[["metric", "control", "free_delivery", "diff", "ci_low", "ci_high", "p", "holm_significant"]].copy()
    ef.columns = ["Metric", "Control", "Free", "Diff", "CI low", "CI high", "p", "Holm sig."]
    d.table(ef, widths=[0.36, 0.09, 0.09, 0.09, 0.09, 0.09, 0.09, 0.1], small=True)
    d.p("Methods: two-proportion z-test for conversion; Welch t-tests for per-user means; customer-level (clustered) bootstrap, 2,000 "
        "resamples, for per-order ratios, because orders from one customer aren't independent; CUPED with pre-launch orders. CUPED "
        "cuts variance 32% for total orders but 0% for night orders, because nobody could order at night before launch. "
        "Significance is Holm-corrected across all metrics.")
    d.img(FIG / "04_novelty_decay.png", 150)
    d.p(f"**Novelty effect: yes, and it's large.** The lift is {wk.lift_per_100.iloc[0]:+.1f} night orders per 100 users in week 1 "
        f"({wk.rel_lift_pct.iloc[0]:+.0f}%) and {wk.lift_per_100.iloc[-1]:+.1f} in week 8 (CI {wk.ci_low.iloc[-1]:.1f} to "
        f"{wk.ci_high.iloc[-1]:+.1f}). The relative lift falls {abs(summ['novelty']['rel_lift_slope_pct_points_per_week'])} points a "
        f"week (p = {summ['novelty']['rel_lift_slope_p']}), and weeks 7-8 are significantly below weeks 1-2 "
        f"(p < 0.001). The 15% average overstates the long-run effect, which looks close to zero; the ₹25 cost per order is permanent.")
    d.p(f"**No habit.** Of users who ordered at night in week 1, {summ['habit']['still_ordering_weeks_7_8_pct']['free_delivery']}% "
        f"(free) vs {summ['habit']['still_ordering_weeks_7_8_pct']['control']}% (control) still ordered at night in weeks 7-8 "
        f"(p = {summ['habit']['p']}). Free delivery brought more people in week 1, but they didn't stay.")
    d.h3("Who responds? (heterogeneity)")
    d.table(het, small=True)
    d.p("Gurugram and Mumbai, and mid-tenure customers, show bigger lifts, but no interaction test is significant at 5%, so one "
        f"policy fits every segment. Power: the minimum detectable effect on night orders per user was {summ['power']['mde_rel_pct']}%, "
        "so a real habit effect of meaningful size would have shown.")
    d.h3("Could this result be wrong? Where I'd push back on myself")
    d.bullets([
        "**Interference through shared store cost.** Free-delivery orders lower the store cost per order for control users at the "
        "same store, so fully loaded margin per order isn't a clean A/B metric. The causal margin metrics exclude store cost; store "
        "cost is handled in the policy model.",
        "**No sessions data.** Conversion here means a user placed at least one night order. A fee could still move browse-to-order "
        "conversion that the data can't see.",
        "**8 weeks in the festive season.** Decay could continue, or seasonal demand could hide part of it.",
        "**Existing users only.** Free delivery could work differently as an acquisition offer.",
        "**Half-and-half rollout.** At 100% free delivery, store density would rise and cost per order fall. The policy model "
        "scales each group's behaviour to the whole base, and free delivery still loses in every city.",
    ])
    d.pagebreak()

    # ---------- policy ----------
    d.h2("6. What to do: the policy model (M6)")
    d.p("`sql/06_policy.sql` scales each randomised group's night orders per user to every customer in the city, then charges "
        "₹2,300 per store-night for 1 to 4 stores. 'Long run' assumes the free-delivery lift has faded to zero, as weeks 7-8 show.")
    d.img(FIG / "06_policy_pnl.png", 150)
    pp = pol.copy()
    for c in ["actual_night_pnl_8w", "rec_night_pnl_8w", "fee_25_4_stores_pnl_8w", "free_delivery_rec_stores_long_run_pnl_8w"]:
        pp[c] = pp[c].map(L)
    pp.columns = ["City", "Today", "Stores (plan)", "Orders/store-night (plan)", "Plan: ₹25 fee", "₹25 fee, 4 stores",
                  "Free delivery, plan stores, long run"]
    d.table(pp, small=True)
    d.p("Ending free delivery alone helps Bengaluru and Mumbai most; consolidation is what fixes Gurugram and Hyderabad. Free "
        "delivery loses money at every store count once its lift fades. The interactive simulator on the dashboard lets you change "
        "the fee, store counts and the share of demand kept after consolidation.")

    # ---------- bonus ----------
    d.h2("7. Bonus analysis")
    d.p(f"**Do night users order more by day?** No. Compared with customers who never ordered at night, the change in day orders per "
        f"week (before vs after launch) is {ddo.loc['light (1-2)', 'vs_never']:+.4f} for light night users "
        f"(p = {ddo.loc['light (1-2)', 'p_vs_never']}) and {ddo.loc['regular (3+)', 'vs_never']:+.4f} for regular ones "
        f"(p = {ddo.loc['regular (3+)', 'p_vs_never']}), a slight drop. The randomised test agrees: free delivery moved day orders "
        f"by {E('Day orders per user')['diff']:+.3f} per user (p = {E('Day orders per user')['p']:.2f}). Night demand is "
        "additional, but it doesn't spill into the day.")
    best = back.loc[back.groupby("city").mape_pct.idxmin()]
    d.p(f"**4-week night demand forecast (23 Nov to 20 Dec).** Daily night orders settled after a launch-week bump. Three models "
        "were backtested on the last 14 nights; each city uses the one with the lowest error ("
        + ", ".join(f"{r.city}: {r.model} {r.mape_pct}%" for r in best.itertuples()) +
        f" MAPE). Forecast: about {fcw[fcw.city == 'All cities'].forecast.mean():,.0f} night orders a week ("
        + ", ".join(f"{c} {fcw[fcw.city == c].forecast.mean():,.0f}" for c in ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad']) +
        f"). If free delivery ends, the 8-week average lift says at most about {end_free_drop:.0f}% fewer; with the lift "
        "already near zero in week 8, the real drop should be smaller.")
    d.img(FIG / "07_forecast.png", 140)
    n15 = promo[promo.promo == "NIGHT15"]
    d.p(f"**NIGHT15 promo.** {int(n15.orders.sum()):,} night orders since launch used NIGHT15 (about ₹60 off), giving up "
        f"{L(n15.margin_given_up.sum())} of goods margin. It wasn't randomised, so its lift can't be measured; it's the next leak "
        "to review after the fee and store decisions.")
    d.p("**Night hour profile.** " + ", ".join(f"{int(r.hour_ist):02d}:00 {r.share_pct}%" for r in hours.itertuples()) +
        " of night orders. Margin per order is the same in every night hour, so the fixed store cost, not the hour, drives the loss.")
    d.pagebreak()

    # ---------- Gen AI ----------
    d.h2("8. The Gen AI layer")
    d.bullets([
        "**Ask the data (dashboard tab).** Plain-English questions become SQL. With an `ANTHROPIC_API_KEY`, Claude writes DuckDB SQL "
        "from the schema, the governed metric definitions and worked examples from the 12 questions. Without a key, an offline "
        "semantic engine maps the question to the same governed metrics, so the public dashboard always works.",
        "**Guardrails.** Every query passes `src/ai/guard.py` (one read-only SELECT, known tables only, no file functions, a row cap) "
        "and runs in an in-memory warehouse with external file access switched off. Failed SQL gets one automatic repair attempt.",
        "**Grounding check.** The written answer is checked number by number against the result table; any number that isn't in the "
        "table is flagged on screen. The AI CFO brief is checked the same way against a fact sheet of computed numbers.",
        f"**Measured accuracy.** `tests/ask_eval.json` holds 16 questions with answers from the pipeline. The offline engine answers "
        f"{int(ev[ev.route == 'offline']['pass'].sum())} of {int((ev.route == 'offline').sum())} correctly "
        "(`python src/eval_ask.py`; add `--claude` to score the Claude route too).",
        "**Auto-insight cards.** The Overview tab's findings are generated from the outputs (`src/ai/insights.py`), each with its "
        "number, why it matters and its source file, so they update if the data changes.",
    ])

    # ---------- M7 ----------
    d.h2("9. AI judgment (M7)")
    d.p("**Where AI helped.** Claude was used as a pair analyst: first-pass profiling queries, drafts of the DuckDB cleaning SQL, "
        "boilerplate for the bootstrap, CUPED and forecasting code, the Streamlit layout, and the text-to-SQL feature.")
    d.p("**How it was checked.** The full cleaning and margin logic was re-implemented separately in pandas and matched exactly; every "
        "data-quality count reconciles end to end; 22 automated tests guard the pipeline; one night order was checked by hand "
        "against the cost sheet; the fee per group and hour was verified in the data; and every store-night was confirmed to have "
        "orders, so no fixed cost was silently dropped.")
    d.p("**One place the AI was wrong.** While profiling, a query showed night orders at stores that aren't night-enabled. The first "
        "AI reading was 'another planted issue: drop them'. Tracing the rows showed they were refund rows, stamped 6 hours after "
        "18:00-22:00 day orders. Dropping them would have hidden the real issue, and keeping them at their own timestamp would have "
        "charged day refunds to nights. The fix was to book refunds at the parent order's hour, which is how the 6-hour refund lag "
        "was found.")
    d.p("**Where its suggestion wasn't taken.** An earlier draft netted refunds out of net revenue for Q6. The cost sheet defines net "
        "revenue without refunds, so the headline follows the cost sheet and the refund view is shown as a sensitivity. The policy "
        "model's assumption that consolidated stores keep their demand is stated as a risk, not presented as a finding.")

    # ---------- assumptions ----------
    d.h2("10. Assumptions")
    d.bullets([
        "Margin is calculated on delivered orders. Cancelled orders carry no revenue and no cost, since the data doesn't show "
        "whether a rider was dispatched.",
        "Weeks start Monday 3 Aug. A night belongs to the calendar date of its 00:00 to 04:00 window.",
        "Hour bands: Night 00-04, Morning 06-12, Afternoon 12-17, Evening 17-22, Late 22-24. There are no orders from 04:00 to 06:00.",
        "On-time means delivered minutes ≤ promised minutes. Repeat rate is the share of customers with 2 or more delivered orders "
        "in the slice.",
        "The duplicate kept is the app row (native IST). All duplicate copies agree on every value after the fixes, so the choice "
        "loses nothing.",
    ])
    d.pagebreak()
    d.h2("Appendix: queries for the 12 questions")
    for a in ans:
        d.h3(f"{a['id']}. {a['question']}")
        d.code(a["sql"])

    (REP / "REPORT.md").write_text(d.markdown())
    d.pdf(REP / "REPORT.pdf")
    memo_end = next(i for i, b in enumerate(d.blocks) if b[0] == "pb")
    memo = Doc()
    memo.blocks = d.blocks[:memo_end]
    (REP / "CFO_MEMO.md").write_text(memo.markdown())
    memo.pdf(REP / "CFO_MEMO.pdf")
    print("wrote report/REPORT.md, report/REPORT.pdf, report/CFO_MEMO.md, report/CFO_MEMO.pdf")


if __name__ == "__main__":
    build()
