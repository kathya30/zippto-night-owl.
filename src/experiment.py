"""Night free-delivery experiment: randomisation checks, effects with 95% CIs, CUPED, clustered bootstrap,
novelty (week-by-week lift), heterogeneity, power, and a habit check."""
import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from pipeline import ROOT, connect

OUT = ROOT / "outputs"
RNG = np.random.default_rng(42)
LAUNCH_WEEK = 9


def customer_table(con):
    return con.execute("""
        WITH pre AS (
          SELECT customer_id, count(*) AS pre_orders, sum(gmv) AS pre_gmv,
                 sum(margin_before_store_cost) AS pre_margin
          FROM order_margin WHERE NOT since_launch GROUP BY 1
        ), post AS (
          SELECT customer_id,
                 count(*) FILTER (WHERE is_night) AS night_orders,
                 count(*) FILTER (WHERE NOT is_night) AS day_orders,
                 count(*) AS all_orders,
                 coalesce(sum(gmv) FILTER (WHERE is_night), 0) AS night_gmv,
                 coalesce(sum(margin_before_store_cost) FILTER (WHERE is_night), 0) AS night_margin,
                 sum(margin_before_store_cost) AS all_margin
          FROM order_margin WHERE since_launch GROUP BY 1
        )
        SELECT e.customer_id, e.experiment_group, c.city,
               date_diff('day', c.signup_date, DATE '2026-09-28') AS tenure_days,
               coalesce(pre.pre_orders, 0) AS pre_orders, coalesce(pre.pre_gmv, 0) AS pre_gmv,
               coalesce(pre.pre_margin, 0) AS pre_margin,
               coalesce(post.night_orders, 0) AS night_orders, coalesce(post.day_orders, 0) AS day_orders,
               coalesce(post.all_orders, 0) AS all_orders, coalesce(post.night_gmv, 0) AS night_gmv,
               coalesce(post.night_margin, 0) AS night_margin, coalesce(post.all_margin, 0) AS all_margin
        FROM experiment e JOIN customers c USING (customer_id)
        LEFT JOIN pre USING (customer_id) LEFT JOIN post USING (customer_id)
    """).df()


def welch(x_t, x_c):
    d = x_t.mean() - x_c.mean()
    se = np.sqrt(x_t.var(ddof=1) / len(x_t) + x_c.var(ddof=1) / len(x_c))
    p = stats.ttest_ind(x_t, x_c, equal_var=False).pvalue
    return d, d - 1.96 * se, d + 1.96 * se, p, se


def boot_ratio(num_t, den_t, num_c, den_c, n=2000):
    """Customer-level (clustered) bootstrap of a difference in ratios, using Poisson weights."""
    diffs = np.empty(n)
    for i in range(n):
        wt = RNG.poisson(1, len(num_t))
        wc = RNG.poisson(1, len(num_c))
        diffs[i] = (wt @ num_t) / (wt @ den_t) - (wc @ num_c) / (wc @ den_c)
    point = num_t.sum() / den_t.sum() - num_c.sum() / den_c.sum()
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    p = 2 * min((diffs <= 0).mean(), (diffs >= 0).mean())
    return point, lo, hi, max(p, 1 / n)


def cuped(df, y, x):
    theta = np.cov(df[y], df[x])[0, 1] / df[x].var()
    return df[y] - theta * (df[x] - df[x].mean())


def run():
    con = connect(read_only=True)
    c = customer_table(con)
    TG, CG = c[c.experiment_group == "free_delivery"], c[c.experiment_group == "control"]
    res = {}

    # 1. Sample ratio mismatch
    n_t, n_c = len(TG), len(CG)
    srm_p = stats.chisquare([n_t, n_c]).pvalue
    res["srm"] = {"treatment": n_t, "control": n_c, "chi2_p": round(srm_p, 3)}

    # 2. Pre-period balance
    bal = []
    for col in ["pre_orders", "pre_gmv", "pre_margin", "tenure_days"]:
        d, lo, hi, p, _ = welch(TG[col], CG[col])
        smd = d / np.sqrt((TG[col].var() + CG[col].var()) / 2)
        bal.append({"metric": col, "control": round(CG[col].mean(), 3), "free_delivery": round(TG[col].mean(), 3),
                    "diff": round(d, 3), "std_mean_diff": round(smd, 3), "p": round(p, 3)})
    ct = pd.crosstab(c.experiment_group, c.city)
    bal.append({"metric": "city_mix", "control": None, "free_delivery": None, "diff": None,
                "std_mean_diff": None, "p": round(stats.chi2_contingency(ct)[1], 3)})
    pre_aov = boot_ratio(TG.pre_gmv.values, TG.pre_orders.values, CG.pre_gmv.values, CG.pre_orders.values, 500)
    bal.append({"metric": "pre_aov", "control": round(CG.pre_gmv.sum() / CG.pre_orders.sum(), 2),
                "free_delivery": round(TG.pre_gmv.sum() / TG.pre_orders.sum(), 2), "diff": round(pre_aov[0], 2),
                "std_mean_diff": None, "p": round(pre_aov[3], 3)})
    pd.DataFrame(bal).to_csv(OUT / "experiment_balance.csv", index=False)

    # 3. Effects
    eff = []

    def add(name, ctrl, trt, d, lo, hi, p, unit=""):
        eff.append({"metric": name, "control": ctrl, "free_delivery": trt, "diff": d, "ci_low": lo, "ci_high": hi,
                    "p": p, "rel_lift_pct": round(100 * d / ctrl, 2) if ctrl else None, "unit": unit})

    conv_t, conv_c = (TG.night_orders > 0).mean(), (CG.night_orders > 0).mean()
    pooled = (conv_t * n_t + conv_c * n_c) / (n_t + n_c)
    z = (conv_t - conv_c) / np.sqrt(pooled * (1 - pooled) * (1 / n_t + 1 / n_c))
    se = np.sqrt(conv_t * (1 - conv_t) / n_t + conv_c * (1 - conv_c) / n_c)
    add("Night conversion (share of users with 1+ night order)", round(100 * conv_c, 2), round(100 * conv_t, 2),
        round(100 * (conv_t - conv_c), 2), round(100 * (conv_t - conv_c - 1.96 * se), 2),
        round(100 * (conv_t - conv_c + 1.96 * se), 2), round(2 * stats.norm.sf(abs(z)), 4), "pp")

    for col, label in [("night_orders", "Night orders per user (8 weeks)"),
                       ("day_orders", "Day orders per user (spillover)")]:
        d, lo, hi, p, _ = welch(TG[col], CG[col])
        add(label, round(CG[col].mean(), 4), round(TG[col].mean(), 4), round(d, 4), round(lo, 4), round(hi, 4), round(p, 4))

    c["night_cuped"] = cuped(c, "night_orders", "pre_orders")
    c["all_cuped"] = cuped(c, "all_orders", "pre_orders")
    for col, raw, label in [("night_cuped", "night_orders", "Night orders per user, CUPED"),
                            ("all_cuped", "all_orders", "All orders per user, CUPED")]:
        t_, c_ = c.loc[c.experiment_group == "free_delivery", col], c.loc[c.experiment_group == "control", col]
        d, lo, hi, p, se_c = welch(t_, c_)
        _, _, _, _, se_raw = welch(TG[raw], CG[raw])
        add(label + f" (variance cut {100 * (1 - (se_c / se_raw) ** 2):.0f}%)", round(CG[raw].mean(), 4),
            round(TG[raw].mean(), 4), round(d, 4), round(lo, 4), round(hi, 4), round(p, 4))

    for num, den, label, unit in [("night_gmv", "night_orders", "Night AOV", "₹"),
                                  ("night_margin", "night_orders", "Night margin per order, before store cost", "₹")]:
        pt, lo, hi, p = boot_ratio(TG[num].values, TG[den].values, CG[num].values, CG[den].values)
        add(label, round(CG[num].sum() / CG[den].sum(), 2), round(TG[num].sum() / TG[den].sum(), 2),
            round(pt, 2), round(lo, 2), round(hi, 2), round(p, 4), unit)

    for col, label in [("night_margin", "Night margin per user, before store cost"),
                       ("all_margin", "Total margin per user, all hours, before store cost")]:
        d, lo, hi, p, _ = welch(TG[col], CG[col])
        add(label, round(CG[col].mean(), 2), round(TG[col].mean(), 2), round(d, 2), round(lo, 2), round(hi, 2),
            round(p, 4), "₹")

    e = pd.DataFrame(eff)
    m = len(e)
    order = e["p"].rank(method="first").astype(int)
    e["holm_significant"] = [p <= 0.05 / (m - r + 1) for p, r in zip(e["p"], order)]
    e.to_csv(OUT / "experiment_effects.csv", index=False)

    # 4. Novelty: week-by-week lift in night orders per 100 assigned users
    wk = con.execute(f"""
        SELECT d.week_no - {LAUNCH_WEEK} + 1 AS post_week, e.experiment_group, d.customer_id, count(*) AS n
        FROM delivered d JOIN experiment e USING (customer_id)
        WHERE d.is_night AND d.since_launch GROUP BY ALL""").df()
    rows = []
    for w in range(1, 9):
        sub = wk[wk.post_week == w]
        vec = {}
        for g, ng in [("free_delivery", n_t), ("control", n_c)]:
            counts = np.zeros(ng)
            vals = sub[sub.experiment_group == g]["n"].values
            counts[:len(vals)] = vals
            vec[g] = counts
        d, lo, hi, p, se = welch(vec["free_delivery"], vec["control"])
        cm = vec["control"].mean()
        rows.append({"post_week": w, "control_per_100": round(100 * cm, 2),
                     "free_per_100": round(100 * vec["free_delivery"].mean(), 2),
                     "lift_per_100": round(100 * d, 2), "ci_low": round(100 * lo, 2), "ci_high": round(100 * hi, 2),
                     "rel_lift_pct": round(100 * d / cm, 1), "p": round(p, 4), "se": 100 * se})
    nov = pd.DataFrame(rows)
    fit = smf.wls("rel_lift_pct ~ post_week", data=nov, weights=1 / nov["se"] ** 2).fit()
    slope_abs = smf.wls("lift_per_100 ~ post_week", data=nov, weights=1 / nov["se"] ** 2).fit()
    early = nov[nov.post_week <= 2]
    late = nov[nov.post_week >= 7]
    diff = early.lift_per_100.mean() - late.lift_per_100.mean()
    se_diff = np.sqrt((early.se ** 2).sum() / 4 + (late.se ** 2).sum() / 4)
    weeks_to_zero = -slope_abs.params["Intercept"] / slope_abs.params["post_week"]
    res["novelty"] = {
        "rel_lift_slope_pct_points_per_week": round(fit.params["post_week"], 2),
        "rel_lift_slope_p": round(fit.pvalues["post_week"], 4),
        "abs_lift_slope_per_100_per_week": round(slope_abs.params["post_week"], 3),
        "abs_lift_slope_p": round(slope_abs.pvalues["post_week"], 4),
        "lift_weeks_1_2_per_100": round(early.lift_per_100.mean(), 2),
        "lift_weeks_7_8_per_100": round(late.lift_per_100.mean(), 2),
        "early_minus_late_p": round(2 * stats.norm.sf(abs(diff / se_diff)), 5),
        "projected_week_lift_hits_zero": round(weeks_to_zero, 1),
    }
    nov.drop(columns="se").to_csv(OUT / "experiment_weekly_lift.csv", index=False)

    # 5. Heterogeneity
    c["is_t"] = (c.experiment_group == "free_delivery").astype(int)
    c["pre_freq"] = pd.qcut(c.pre_orders.rank(method="first"), 3, labels=["light", "medium", "heavy"])
    c["tenure"] = pd.qcut(c.tenure_days.rank(method="first"), 3, labels=["newer", "mid", "older"])
    het = []
    for seg in ["city", "pre_freq", "tenure"]:
        inter = smf.ols(f"night_orders ~ is_t * C({seg})", data=c).fit(cov_type="HC1")
        terms = [t for t in inter.params.index if t.startswith("is_t:")]
        f_p = inter.f_test(", ".join(f"{t} = 0" for t in terms)).pvalue if terms else np.nan
        for lvl, g in c.groupby(seg, observed=True):
            gt, gc = g[g.is_t == 1].night_orders, g[g.is_t == 0].night_orders
            d, lo, hi, p, _ = welch(gt, gc)
            het.append({"segment": seg, "level": str(lvl), "users": len(g), "control": round(gc.mean(), 4),
                        "free_delivery": round(gt.mean(), 4), "lift": round(d, 4), "ci_low": round(lo, 4),
                        "ci_high": round(hi, 4), "rel_lift_pct": round(100 * d / gc.mean(), 1),
                        "interaction_p": round(float(f_p), 4)})
    pd.DataFrame(het).to_csv(OUT / "experiment_heterogeneity.csv", index=False)

    # 6. Power: minimum detectable effect on night orders per user at 80% power, alpha 0.05
    sd = c.night_orders.std()
    mde = (stats.norm.ppf(0.975) + stats.norm.ppf(0.8)) * sd * np.sqrt(1 / n_t + 1 / n_c)
    res["power"] = {"mde_night_orders_per_user": round(mde, 4),
                    "mde_rel_pct": round(100 * mde / CG.night_orders.mean(), 1)}

    # 7. Habit check: of users who ordered at night in post-week 1, how many still order in week 7-8?
    first = wk[wk.post_week == 1][["customer_id", "experiment_group"]].drop_duplicates()
    later = wk[wk.post_week >= 7][["customer_id"]].drop_duplicates().assign(still=1)
    hb = first.merge(later, on="customer_id", how="left").fillna({"still": 0})
    habit = hb.groupby("experiment_group")["still"].agg(["mean", "count"]).reset_index()
    a = hb[hb.experiment_group == "free_delivery"].still
    b = hb[hb.experiment_group == "control"].still
    res["habit"] = {"week1_night_users": habit.set_index("experiment_group")["count"].to_dict(),
                    "still_ordering_weeks_7_8_pct": (habit.set_index("experiment_group")["mean"] * 100).round(1).to_dict(),
                    "p": round(stats.ttest_ind(a, b, equal_var=False).pvalue, 4)}
    weekly_active = wk.groupby(["post_week", "experiment_group"]).customer_id.nunique().unstack()
    weekly_active = (weekly_active / pd.Series({"free_delivery": n_t, "control": n_c}) * 100).round(2)
    weekly_active.to_csv(OUT / "experiment_weekly_active_pct.csv")

    (OUT / "experiment_summary.json").write_text(json.dumps(res, indent=2, default=float))
    print(e[["metric", "control", "free_delivery", "diff", "ci_low", "ci_high", "p"]].to_string(index=False))
    print(json.dumps(res, indent=2, default=float))
    con.close()


if __name__ == "__main__":
    run()
