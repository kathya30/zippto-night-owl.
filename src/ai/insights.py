"""Auto-insights: a ranked list of findings computed from the pipeline outputs, each with the number,
why it matters and the source file. Optionally, Claude turns the fact sheet into a CFO-style brief,
and the brief is rejected if it states any number that is not in the fact sheet."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs"


def L(x):
    return f"₹{x / 100000:.2f} lakh" if abs(x) >= 100000 else f"₹{x:,.0f}"


def facts():
    band = pd.read_csv(OUT / "ue_by_band.csv").set_index("hour_band")
    q6 = pd.read_csv(OUT / "questions" / "Q6.csv").set_index("band")
    city = pd.read_csv(OUT / "ue_by_city_band.csv")
    dens = pd.read_csv(OUT / "density_by_city.csv").set_index("city")
    pol = pd.read_csv(OUT / "policy_by_city.csv").set_index("city")
    eff = pd.read_csv(OUT / "experiment_effects.csv")
    wk = pd.read_csv(OUT / "experiment_weekly_lift.csv")
    summ = json.loads((OUT / "experiment_summary.json").read_text())
    promo = pd.read_csv(OUT / "bonus_night_promo.csv")
    dd = pd.read_csv(OUT / "bonus_night_users_day_orders.csv").set_index("night_user")
    fc = pd.read_csv(OUT / "bonus_forecast_weekly.csv")
    e = eff.set_index("metric")
    night = city[city.band == "Night"].set_index("city")
    f = {
        "night_cm_per_order": float(q6.loc["Night", "cm_per_order"]),
        "day_cm_per_order": float(q6.loc["Day", "cm_per_order"]),
        "night_cm_total_8w": float(q6.loc["Night", "cm_total"]),
        "night_margin_before_store_cost": float(q6.loc["Night", "margin_before_store_cost"]),
        "night_store_cost_total": float(q6.loc["Night", "store_cost"]),
        "night_orders_8w": int(q6.loc["Night", "orders"]),
        "night_store_cost_per_order": float(band.loc["Night 00-04", "store_cost_per_order"]),
        "worst_city": night["cm_per_order"].idxmin(),
        "worst_city_cm": float(night["cm_per_order"].min()),
        "best_city": night["cm_per_order"].idxmax(),
        "best_city_cm": float(night["cm_per_order"].max()),
        "density": dens["orders_per_store_night"].to_dict(),
        "breakeven_fee25": dens["breakeven_orders_fee25"].to_dict(),
        "breakeven_free": dens["breakeven_orders_free"].to_dict(),
        "rec_stores": pol["rec_stores"].to_dict(),
        "rec_pnl_total_8w": float(pol["rec_night_pnl_8w"].sum()),
        "actual_pnl_total_8w": float(pol["actual_night_pnl_8w"].sum()),
        "lift_pct": float(e.loc["Night orders per user (8 weeks)", "rel_lift_pct"]),
        "conversion_diff_pp": float(e.loc["Night conversion (share of users with 1+ night order)", "diff"]),
        "conversion_p": float(e.loc["Night conversion (share of users with 1+ night order)", "p"]),
        "week1_rel_lift": float(wk.loc[wk.post_week == 1, "rel_lift_pct"].iloc[0]),
        "week8_rel_lift": float(wk.loc[wk.post_week == 8, "rel_lift_pct"].iloc[0]),
        "novelty_slope": summ["novelty"]["rel_lift_slope_pct_points_per_week"],
        "habit_retention": summ["habit"]["still_ordering_weeks_7_8_pct"],
        "margin_per_order_cost_of_free": float(e.loc["Night margin per order, before store cost", "diff"]),
        "total_margin_per_user_diff": float(e.loc["Total margin per user, all hours, before store cost", "diff"]),
        "total_margin_per_user_ci": [float(e.loc["Total margin per user, all hours, before store cost", "ci_low"]),
                                     float(e.loc["Total margin per user, all hours, before store cost", "ci_high"])],
        "day_spillover_p": float(e.loc["Day orders per user (spillover)", "p"]),
        "night15_orders": int(promo[promo.promo == "NIGHT15"].orders.sum()),
        "night15_margin_given_up": float(promo[promo.promo == "NIGHT15"].margin_given_up.sum()),
        "regular_night_users_day_change": float(dd.loc["regular (3+)", "vs_never"]),
        "forecast_weekly_night_orders": float(fc[fc.city == "All cities"].forecast.mean()),
    }
    return f


def cards(f=None):
    f = f or facts()
    out = [
        dict(title="Nights lose money today",
             value=f"{f['night_cm_per_order']:+.2f} ₹/order",
             detail=f"{L(f['night_cm_total_8w'])} over 8 weeks on {f['night_orders_8w']:,} night orders. Day orders earn ₹{f['day_cm_per_order']:.2f} each.",
             so_what="The CFO is right about today's numbers.", source="outputs/questions/Q6.csv"),
        dict(title="It's a density problem, not a pricing problem",
             value=f"₹{f['night_margin_before_store_cost']:.2f} before store cost",
             detail=f"Each night order covers its own rider and packaging. The ₹2,300 store-night cost adds ₹{f['night_store_cost_per_order']:.2f} per order.",
             so_what="Fix the fixed cost per order: more orders per store-night, or fewer store-nights.",
             source="outputs/ue_by_band.csv"),
        dict(title=f"{f['worst_city']} is the worst city",
             value=f"₹{f['worst_city_cm']:.2f} per night order",
             detail=f"{f['worst_city']} averages {f['density'][f['worst_city']]} orders per store-night against a break-even of about "
                    f"{f['breakeven_fee25'][f['worst_city']]:.0f} with the ₹25 fee. {f['best_city']} is closest to break-even at ₹{f['best_city_cm']:.2f}.",
             so_what="Cut night stores where density is half of break-even.", source="outputs/density_by_city.csv"),
        dict(title="Free delivery buys a fading bump",
             value=f"+{f['lift_pct']:.1f}% night orders, fading to {f['week8_rel_lift']:+.1f}% by week 8",
             detail=f"Week 1 lift was {f['week1_rel_lift']:+.1f}%; it falls about {abs(f['novelty_slope']):.1f} points a week. "
                    f"It did not get more people to try nights ({f['conversion_diff_pp']:+.2f} pp, p = {f['conversion_p']:.2f}).",
             so_what="Growth's habit claim is not supported.", source="outputs/experiment_weekly_lift.csv"),
        dict(title="No habit formed",
             value=f"{f['habit_retention']['free_delivery']}% vs {f['habit_retention']['control']}%",
             detail="Share of week-1 night customers still ordering at night in weeks 7-8, free delivery vs control.",
             so_what="Free delivery did not make early night users stickier.", source="outputs/experiment_summary.json"),
        dict(title="Free delivery costs margin on every order",
             value=f"₹{f['margin_per_order_cost_of_free']:.2f} per night order",
             detail=f"Total margin per user over 8 weeks changes by ₹{f['total_margin_per_user_diff']:.2f} "
                    f"(95% CI ₹{f['total_margin_per_user_ci'][0]:.2f} to ₹{f['total_margin_per_user_ci'][1]:.2f}), even counting the extra orders.",
             so_what="End free night delivery.", source="outputs/experiment_effects.csv"),
        dict(title="The fix turns nights positive",
             value=f"{L(f['actual_pnl_total_8w'])} → {L(f['rec_pnl_total_8w'])} per 8 weeks",
             detail="Keep the ₹25 fee and run " + ", ".join(f"{k} {v}" for k, v in f["rec_stores"].items()) + " night stores.",
             so_what="Assumes consolidated stores keep the city's night demand; pilot in one city first.",
             source="outputs/policy_by_city.csv"),
        dict(title="NIGHT15 promo is a smaller leak",
             value=f"{L(f['night15_margin_given_up'])} margin given up",
             detail=f"{f['night15_orders']:,} night orders used NIGHT15 since launch. The promo was not randomised, so its lift can't be measured here.",
             so_what="Review it next, after the fee and store decisions.", source="outputs/bonus_night_promo.csv"),
    ]
    return out


BRIEF_SCHEMA = {"type": "object", "properties": {"brief": {"type": "string"}}, "required": ["brief"],
                "additionalProperties": False}


def ai_brief(f=None):
    from ai import llm
    from ai.ask import numbers_in
    f = f or facts()
    sheet = json.dumps(f, indent=1, default=str)
    out, meta = llm.structured(
        "You write a 120-word brief for a CFO. Use only numbers from the fact sheet, rounded as given or to 1 decimal. "
        "Structure: decision, three reasons, one risk. Plain sentences, no headings.",
        f"Fact sheet (JSON):\n{sheet}", BRIEF_SCHEMA, effort="medium")
    text = out["brief"]
    pool = [float(x) for x in numbers_in(sheet)]
    extra = [n for n in numbers_in(text) if n not in (0, 1, 2, 3, 4, 7, 8, 15, 25, 100, 2300)
             and not any(abs(n - p) <= max(0.06, abs(p) * 0.006) or abs(n - p / 100000) <= 0.06 for p in pool)]
    return text, extra, meta
