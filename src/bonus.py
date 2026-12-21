"""Bonus analyses: night demand forecast with backtest, whether night users order more by day,
the NIGHT15 promo, and the night hour profile."""
import json

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from pipeline import ROOT, connect

OUT = ROOT / "outputs"
H = 28
BACKTEST = 14


def models(train, h):
    out = {
        "mean_14": np.repeat(train[-14:].mean(), h),
        "seasonal_naive_7": np.tile(train[-7:], int(np.ceil(h / 7)))[:h],
    }
    try:
        hw = ExponentialSmoothing(train, trend=None, seasonal="add", seasonal_periods=7,
                                  initialization_method="estimated").fit()
        out["holt_winters"] = hw.forecast(h)
    except Exception:
        pass
    return out


def forecast(con):
    daily = con.execute("""
        SELECT city, order_date, count(*) AS night_orders FROM delivered
        WHERE is_night AND since_launch GROUP BY 1, 2 ORDER BY 1, 2""").df()
    tot = daily.groupby("order_date", as_index=False).night_orders.sum().assign(city="All cities")
    daily = pd.concat([daily, tot])
    last = daily.order_date.max()
    fdates = pd.date_range(last + pd.Timedelta(days=1), periods=H)
    back_rows, fc_rows = [], []
    for city, g in daily.groupby("city"):
        y = g.sort_values("order_date").night_orders.to_numpy(float)
        y_fit = y[7:]  # drop launch week bump
        train, test = y_fit[:-BACKTEST], y_fit[-BACKTEST:]
        scores = {}
        for name, pred in models(train, BACKTEST).items():
            scores[name] = float(np.mean(np.abs(pred - test) / test) * 100)
            back_rows.append({"city": city, "model": name, "mape_pct": round(scores[name], 2)})
        best = min(scores, key=scores.get)
        pred = models(y_fit, H)[best]
        resid = test - models(train, BACKTEST)[best]
        band = np.quantile(np.abs(resid), 0.8)
        for d, p in zip(fdates, pred):
            fc_rows.append({"city": city, "date": d.date(), "model": best, "forecast": round(float(p), 1),
                            "low_80": round(float(p - band), 1), "high_80": round(float(p + band), 1)})
    back = pd.DataFrame(back_rows)
    fc = pd.DataFrame(fc_rows)
    back.to_csv(OUT / "bonus_forecast_backtest.csv", index=False)
    fc.to_csv(OUT / "bonus_forecast_daily.csv", index=False)
    weekly = fc.assign(week=lambda d: pd.to_datetime(d.date).dt.to_period("W-SUN").astype(str)) \
               .groupby(["city", "week"], as_index=False)[["forecast", "low_80", "high_80"]].sum().round(0)
    weekly.to_csv(OUT / "bonus_forecast_weekly.csv", index=False)
    return back, weekly


def night_users_day_orders(con):
    """Diff-in-diff: change in day orders per week (before vs after launch) for night users vs never-night users."""
    df = con.execute("""
        WITH nu AS (SELECT customer_id, count(*) AS n FROM delivered WHERE is_night AND since_launch GROUP BY 1),
        day AS (
          SELECT customer_id,
                 count(*) FILTER (WHERE NOT since_launch) / 8.0 AS pre_day_pw,
                 count(*) FILTER (WHERE since_launch AND NOT is_night) / 8.0 AS post_day_pw
          FROM delivered GROUP BY 1)
        SELECT e.customer_id, e.experiment_group,
               CASE WHEN nu.n IS NULL THEN 'never' WHEN nu.n <= 2 THEN 'light (1-2)' ELSE 'regular (3+)' END AS night_user,
               coalesce(day.pre_day_pw, 0) AS pre_day_pw, coalesce(day.post_day_pw, 0) AS post_day_pw
        FROM experiment e LEFT JOIN nu USING (customer_id) LEFT JOIN day USING (customer_id)""").df()
    df["change"] = df.post_day_pw - df.pre_day_pw
    fit = smf.ols("change ~ C(night_user, Treatment('never'))", data=df).fit(cov_type="HC1")
    rows = []
    for lvl, g in df.groupby("night_user"):
        key = f"C(night_user, Treatment('never'))[T.{lvl}]"
        rows.append({"night_user": lvl, "customers": len(g), "pre_day_orders_pw": round(g.pre_day_pw.mean(), 3),
                     "post_day_orders_pw": round(g.post_day_pw.mean(), 3), "change": round(g.change.mean(), 4),
                     "vs_never": round(fit.params.get(key, 0.0), 4),
                     "p_vs_never": round(fit.pvalues.get(key, np.nan), 4) if key in fit.params else None})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "bonus_night_users_day_orders.csv", index=False)
    return out


def promo_and_hours(con):
    promo = con.execute("""
        SELECT coalesce(promo_code, 'none') AS promo, experiment_group, count(*) AS orders,
               round(avg(discount), 2) AS avg_discount, round(avg(gmv), 2) AS aov,
               round(avg(margin_before_store_cost), 2) AS vm_per_order,
               round(sum(0.22 * discount)) AS margin_given_up
        FROM order_margin WHERE is_night AND since_launch GROUP BY 1, 2 ORDER BY 1, 2""").df()
    promo.to_csv(OUT / "bonus_night_promo.csv", index=False)
    hours = con.execute("""
        SELECT hour_ist, count(*) AS orders, round(avg(gmv), 2) AS aov,
               round(avg(margin_before_store_cost), 2) AS vm_per_order,
               round(100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
        FROM order_margin WHERE is_night AND since_launch GROUP BY 1 ORDER BY 1""").df()
    hours["share_pct"] = (100 * hours.orders / hours.orders.sum()).round(1)
    hours.to_csv(OUT / "bonus_night_hours.csv", index=False)
    return promo, hours


def run():
    con = connect(read_only=True)
    back, weekly = forecast(con)
    dd = night_users_day_orders(con)
    promo, hours = promo_and_hours(con)
    print(back.pivot(index="city", columns="model", values="mape_pct"))
    print(weekly[weekly.city == "All cities"])
    print(dd.to_string(index=False))
    print(promo.to_string(index=False))
    print(hours.to_string(index=False))
    con.close()


if __name__ == "__main__":
    run()
