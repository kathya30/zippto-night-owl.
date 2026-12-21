"""Independent re-implementation of cleaning and margin in pandas, with no SQL.
It must match the DuckDB pipeline exactly, or the run fails."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import ROOT, connect

RAW = ROOT / "data" / "raw"
CITY = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai",
        "bombay": "Mumbai", "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad",
        "hyd": "Hyderabad"}


def pandas_numbers():
    o = pd.read_csv(RAW / "orders.csv", dtype={"created_at": str, "promo_code": str})
    cost = json.loads((RAW / "cost_sheet.json").read_text())
    rider = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]
    stores = pd.read_csv(RAW / "stores.csv")
    exp = pd.read_csv(RAW / "experiment_assignment.csv")

    o["city"] = o["city"].str.strip().str.lower().map(CITY)
    utc = o["created_at"].str.endswith("Z")
    ts = pd.to_datetime(o["created_at"].str.replace("T", " ").str.replace("Z", ""))
    o["ts"] = np.where(utc, ts + pd.Timedelta(minutes=330), ts)
    o["ts"] = pd.to_datetime(o["ts"])
    test = (o["is_test"].astype(str) == "True") | (o["customer_id"] == "C_TEST_QA") | o["order_id"].str.startswith("T")
    o = o[~test].copy()
    o["pref"] = (o["source_system"] != "app").astype(int)
    o = o.sort_values(["order_id", "pref", "created_at"]).drop_duplicates("order_id", keep="first")
    ref = o[o["status"] == "REFUNDED"].copy()
    ref["parent"] = ref["order_id"].str.replace("-R", "", regex=False)
    refund = (-ref.set_index("parent")["gmv"]).rename("refund")
    o = o[o["status"] != "REFUNDED"].join(refund, on="order_id")
    o["refund"] = o["refund"].fillna(0)
    d = o[o["status"] == "DELIVERED"].copy()
    d["hour"] = d["ts"].dt.hour
    d["night"] = d["hour"] < 4
    d["date"] = d["ts"].dt.normalize()
    d["since"] = d["ts"] >= pd.Timestamp("2026-09-28")
    d["vm"] = (cost["gross_margin_on_goods"] * (d["gmv"] - d["discount"]) + d["delivery_fee"]
               - d["hour"].map(rider) - cost["packaging_cost_per_order"])
    post = d[d["since"]]
    night_stores = stores[stores["night_enabled"]]
    n_nights = (post["date"].max() - pd.Timestamp("2026-09-28")).days + 1
    store_cost = len(night_stores) * n_nights * cost["night_store_cost_per_store_per_night_inr"]
    pn, pdy = post[post["night"]], post[~post["night"]]
    pn_e = pn.merge(exp, on="customer_id")
    per_user = pn_e.groupby("experiment_group").size() / exp.groupby("experiment_group").size()
    return {
        "delivered_orders": int(len(d)),
        "post_launch_night_orders": int(len(pn)),
        "night_share_pct": round(100 * len(pn) / len(post), 2),
        "aov_night": round(pn["gmv"].mean(), 2),
        "aov_day": round(pdy["gmv"].mean(), 2),
        "cm_night": round((pn["vm"].sum() - store_cost) / len(pn), 2),
        "cm_day": round(pdy["vm"].mean(), 2),
        "net_gmv_total_post": round((post["gmv"] - post["refund"]).sum(), 2),
        "refund_rate_night": round(100 * pn["refund"].sum() / pn["gmv"].sum(), 2),
        "lift_pct": round(100 * (per_user["free_delivery"] / per_user["control"] - 1), 2),
    }


def sql_numbers():
    con = connect(read_only=True)
    one = lambda s: con.execute(s).fetchone()[0]
    out = {
        "delivered_orders": one("SELECT count(*) FROM delivered"),
        "post_launch_night_orders": one("SELECT count(*) FROM delivered WHERE since_launch AND is_night"),
        "night_share_pct": one("SELECT round(100.0*count(*) FILTER (WHERE is_night)/count(*),2) FROM delivered WHERE since_launch"),
        "aov_night": one("SELECT round(avg(gmv),2) FROM delivered WHERE since_launch AND is_night"),
        "aov_day": one("SELECT round(avg(gmv),2) FROM delivered WHERE since_launch AND NOT is_night"),
        "cm_night": one("""SELECT round((sum(margin_before_store_cost) - (SELECT sum(night_store_cost) FROM store_night_cost))
                              / count(*), 2) FROM order_margin WHERE since_launch AND is_night"""),
        "cm_day": one("SELECT round(avg(contribution_margin),2) FROM order_margin WHERE since_launch AND NOT is_night"),
        "net_gmv_total_post": one("SELECT round(sum(gmv-refund_amount),2) FROM delivered WHERE since_launch"),
        "refund_rate_night": one("SELECT round(100.0*sum(refund_amount)/sum(gmv),2) FROM delivered WHERE since_launch AND is_night"),
        "lift_pct": one("""WITH r AS (SELECT e.experiment_group g, count(d.order_id)/count(DISTINCT e.customer_id) pu
                           FROM experiment e LEFT JOIN delivered d ON d.customer_id=e.customer_id AND d.is_night AND d.since_launch
                           GROUP BY 1) SELECT round(100*((SELECT pu FROM r WHERE g='free_delivery')/(SELECT pu FROM r WHERE g='control')-1),2)"""),
    }
    con.close()
    return out


def run():
    p, s = pandas_numbers(), sql_numbers()
    rows = [{"metric": k, "pandas": p[k], "sql": s[k], "match": abs(float(p[k]) - float(s[k])) < 0.011} for k in p]
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "outputs" / "validation_pandas_vs_sql.csv", index=False)
    print(df.to_string(index=False))
    if not df["match"].all():
        raise SystemExit("Validation failed: pandas and SQL disagree")
    print("All metrics match between the pandas re-implementation and the SQL pipeline.")


if __name__ == "__main__":
    run()
