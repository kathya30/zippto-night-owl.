"""Semantic layer: governed metric definitions plus an offline question parser.
The offline parser needs no API key, so the live dashboard can always answer common questions,
and its SQL is generated from the same metric definitions the report uses."""
import re
from dataclasses import dataclass, field

LAUNCH = "TIMESTAMP '2026-09-28 00:00:00'"

METRICS = {
    "orders":       dict(label="Delivered orders", expr="count(*)", fmt="int",
                         kw=[r"how many orders", r"number of orders", r"order count", r"\borders\b", r"volume"]),
    "gmv":          dict(label="GMV", expr="round(sum(gmv), 2)", fmt="inr", kw=[r"\bgmv\b", r"gross merchandise", r"sales"]),
    "net_gmv":      dict(label="Net GMV (GMV minus refunds)", expr="round(sum(gmv - refund_amount), 2)", fmt="inr",
                         kw=[r"net gmv", r"net sales", r"gmv minus refund", r"net of refund"]),
    "aov":          dict(label="Average order value", expr="round(avg(gmv), 2)", fmt="inr",
                         kw=[r"\baov\b", r"average order value", r"basket size", r"average basket", r"order value"]),
    "on_time":      dict(label="On-time %", expr="round(100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2)",
                         fmt="pct", kw=[r"on[- ]time", r"\blate\b", r"\bsla\b", r"punctual"]),
    "delivery_min": dict(label="Average delivery minutes", expr="round(avg(delivered_minutes), 2)", fmt="num",
                         kw=[r"delivery time", r"minutes to deliver", r"how fast", r"how long"]),
    "cm_per_order": dict(label="Contribution margin per order", expr="round(avg(contribution_margin), 2)", fmt="inr",
                         kw=[r"margin per order", r"contribution margin", r"profit per order", r"unit economics",
                             r"per order margin", r"\bmargin\b", r"\bcm\b"]),
    "cm_total":     dict(label="Total contribution margin", expr="round(sum(contribution_margin), 0)", fmt="inr",
                         kw=[r"total margin", r"\bprofit\b", r"\bloss\b", r"losing money", r"making money", r"p&l", r"burn"]),
    "refund_rate":  dict(label="Refund rate (refunded GMV % of GMV)", expr="round(100.0 * sum(refund_amount) / sum(gmv), 2)",
                         fmt="pct", kw=[r"refund"]),
    "discount":     dict(label="Average discount", expr="round(avg(discount), 2)", fmt="inr", kw=[r"discount", r"promo cost"]),
    "fee":          dict(label="Average delivery fee", expr="round(avg(delivery_fee), 2)", fmt="inr", kw=[r"delivery fee", r"\bfee\b"]),
    "repeat_rate":  dict(label="Repeat rate (customers with 2+ orders)", expr=None, fmt="pct", kw=[r"repeat", r"come back", r"retention"]),
    "night_share":  dict(label="Night share of orders", expr=None, fmt="pct",
                         kw=[r"share of (orders|night)", r"night share", r"% of orders", r"percent(age)? of orders", r"what share"]),
    "cancel_rate":  dict(label="Cancel rate", expr=None, fmt="pct", kw=[r"cancel"]),
    "per_user":     dict(label="Night orders per assigned user", expr=None, fmt="num4",
                         kw=[r"per (assigned )?user", r"per customer", r"\blift\b", r"uplift"]),
    "density":      dict(label="Night orders per store-night", expr=None, fmt="num",
                         kw=[r"per store[- ]night", r"density", r"store[- ]night", r"break[- ]even"]),
    "customers":    dict(label="Customers", expr="count(DISTINCT customer_id)", fmt="int",
                         kw=[r"how many customers", r"number of customers", r"unique customers", r"\busers\b"]),
}

DIMS = {
    "band":  dict(col="CASE WHEN is_night THEN 'Night' ELSE 'Day' END", alias="band",
                  kw=[r"night (and|vs\.?|versus|or) day", r"day (and|vs\.?|versus|or) night", r"night.*\bday\b|\bday\b.*night"]),
    "city":  dict(col="city", alias="city", kw=[r"by city", r"per city", r"each city", r"which city", r"cities", r"city[- ]wise"]),
    "hour":  dict(col="hour_ist", alias="hour", kw=[r"by hour\b(?! band)", r"hourly", r"each hour", r"which hour", r"hour of"]),
    "hour_band": dict(col="hour_band", alias="hour_band", kw=[r"hour band", r"time of day", r"daypart", r"by band"]),
    "week":  dict(col="week_no", alias="week", kw=[r"by week", r"weekly", r"each week", r"over time", r"trend", r"week by week"]),
    "group": dict(col="experiment_group", alias="experiment_group",
                  kw=[r"by group", r"free[- ]delivery (vs\.?|versus|and) control", r"control (vs\.?|versus|and) free",
                      r"experiment", r"treatment", r"\bgroups?\b"]),
    "store": dict(col="store_id", alias="store", kw=[r"by store", r"each store", r"which store", r"per store\b(?!-night)"]),
    "promo": dict(col="coalesce(promo_code, 'none')", alias="promo", kw=[r"promo", r"coupon", r"night15", r"save15"]),
}

CITY_ALIASES = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai",
                "bombay": "Mumbai", "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad",
                "hyd": "Hyderabad"}


@dataclass
class Plan:
    metric: str
    dims: list = field(default_factory=list)
    filters: dict = field(default_factory=dict)
    period: str = "all"
    order: str = "desc"
    notes: list = field(default_factory=list)


def _hit(patterns, q):
    return any(re.search(p, q) for p in patterns)


def parse(question):
    q = " " + question.lower().strip() + " "
    metric = None
    # most specific first
    for key in ["night_share", "per_user", "density", "net_gmv", "refund_rate", "repeat_rate", "cancel_rate", "on_time",
                "aov", "cm_total", "cm_per_order", "discount", "fee", "delivery_min", "customers", "gmv", "orders"]:
        if _hit(METRICS[key]["kw"], q):
            metric = key
            break
    if metric == "cm_total" and re.search(r"per order|each order|per night order", q):
        metric = "cm_per_order"
    if metric is None:
        return None
    plan = Plan(metric=metric)

    for d in ["band", "city", "hour", "hour_band", "week", "group", "store", "promo"]:
        if _hit(DIMS[d]["kw"], q):
            plan.dims.append(d)
    if metric == "per_user" and "group" not in plan.dims:
        plan.dims.append("group")
    if metric == "night_share":
        plan.dims = [d for d in plan.dims if d != "band"]

    cities = sorted({v for k, v in CITY_ALIASES.items() if re.search(rf"\b{k}\b", q)})
    if cities and "city" not in plan.dims:
        plan.filters["city"] = cities
    if "band" not in plan.dims and metric not in ("night_share",):
        if re.search(r"\bnight\b|late[- ]night|midnight|00:00|night[- ]time", q):
            plan.filters["is_night"] = True
        elif re.search(r"\bday(time)?\b orders|\bdaytime\b|during the day", q):
            plan.filters["is_night"] = False
    if "group" not in plan.dims:
        if re.search(r"free[- ]delivery", q):
            plan.filters["experiment_group"] = "free_delivery"
        elif re.search(r"\bcontrol\b", q):
            plan.filters["experiment_group"] = "control"
    m = re.search(r"\bweek\s*(\d{1,2})\b", q)
    if m and "week" not in plan.dims:
        plan.filters["week_no"] = int(m.group(1))

    if re.search(r"before (the )?launch|pre[- ]launch|first 8 weeks", q):
        plan.period = "pre"
    elif re.search(r"since (the )?launch|after (the )?launch|post[- ]launch|last 8 weeks", q):
        plan.period = "since"
    elif re.search(r"all 16 weeks|all weeks|overall|whole period", q):
        plan.period = "all"
    elif plan.filters.get("is_night") is not None or "band" in plan.dims or metric in ("night_share", "per_user", "density") \
            or "group" in plan.dims or "experiment_group" in plan.filters:
        plan.period = "since"
        plan.notes.append("Used the 8 weeks since night launch (28 Sep), because the question is about nights or the experiment.")

    if re.search(r"most negative|worst|lowest|least|smallest|bottom|weakest", q):
        plan.order = "asc"
    return plan


def _where(plan, table="order_margin"):
    w = []
    if plan.period == "since":
        w.append(f"ts_ist >= {LAUNCH}")
    elif plan.period == "pre":
        w.append(f"ts_ist < {LAUNCH}")
    f = plan.filters
    if "city" in f:
        w.append("city IN (" + ", ".join(f"'{c}'" for c in f["city"]) + ")")
    if "is_night" in f:
        w.append("is_night" if f["is_night"] else "NOT is_night")
    if "experiment_group" in f:
        w.append(f"experiment_group = '{f['experiment_group']}'")
    if "week_no" in f:
        w.append(f"week_no = {int(f['week_no'])}")
    return w


def to_sql(plan):
    m = METRICS[plan.metric]
    dims = [DIMS[d] for d in plan.dims]
    sel_dims = [f"{d['col']} AS {d['alias']}" for d in dims]
    grp = ", ".join(str(i + 1) for i in range(len(dims)))
    order_col = "value"
    natural = {"week", "hour", "hour_band"}
    if plan.metric == "night_share":
        where = _where(plan)
        sql = (f"SELECT {', '.join(sel_dims + [''])}count(*) FILTER (WHERE is_night) AS night_orders, count(*) AS all_orders, "
               f"round(100.0 * count(*) FILTER (WHERE is_night) / count(*), 2) AS value FROM order_margin")
    elif plan.metric == "repeat_rate":
        where = _where(plan)
        inner_dims = ", ".join(f"{d['col']} AS {d['alias']}" for d in dims)
        inner = (f"SELECT {inner_dims + ', ' if dims else ''}customer_id, count(*) AS n FROM order_margin"
                 + (f" WHERE {' AND '.join(where)}" if where else "") + f" GROUP BY ALL")
        outer_dims = ", ".join(d["alias"] for d in dims)
        sql = (f"SELECT {outer_dims + ', ' if dims else ''}count(*) AS customers, count(*) FILTER (WHERE n >= 2) AS repeat_customers, "
               f"round(100.0 * count(*) FILTER (WHERE n >= 2) / count(*), 2) AS value FROM ({inner}) t"
               + (f" GROUP BY {outer_dims}" if dims else ""))
        where = []
        if dims:
            sql += f" ORDER BY {'1' if plan.dims[0] in natural else 'value ' + plan.order.upper()}"
        return sql
    elif plan.metric == "cancel_rate":
        where = _where(plan, "orders")
        sql = (f"SELECT {', '.join(sel_dims + [''])}count(*) FILTER (WHERE status = 'CANCELLED') AS cancelled, count(*) AS orders, "
               f"round(100.0 * avg(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END), 2) AS value FROM orders")
    elif plan.metric == "per_user":
        f = dict(plan.filters)
        conds = ["d.is_night", f"d.ts_ist >= {LAUNCH}"]
        if "city" in f:
            conds.append("e.city IN (" + ", ".join(f"'{c}'" for c in f["city"]) + ")")
        city_dim = "city" in plan.dims
        sql = ("SELECT e.experiment_group" + (", e.city" if city_dim else "") +
               ", count(DISTINCT e.customer_id) AS assigned_users, count(d.order_id) AS night_orders, "
               "round(count(d.order_id) / count(DISTINCT e.customer_id), 4) AS value "
               f"FROM experiment e LEFT JOIN order_margin d ON d.customer_id = e.customer_id AND {' AND '.join(conds)}"
               + (" WHERE e.city IN (" + ", ".join(f"'{c}'" for c in f["city"]) + ")" if "city" in f else "")
               + " GROUP BY ALL ORDER BY " + ("2, 1" if city_dim else "1"))
        return sql
    elif plan.metric == "density":
        sel = []
        if "city" in plan.dims:
            sel.append("city")
        if "store" in plan.dims:
            sel.append("store_id AS store")
        w = []
        if "city" in plan.filters:
            w.append("city IN (" + ", ".join(f"'{c}'" for c in plan.filters["city"]) + ")")
        sql = (f"SELECT {', '.join(sel + [''])}count(*) AS store_nights, round(avg(night_orders), 1) AS value, "
               f"min(night_orders) AS min_orders, max(night_orders) AS max_orders FROM store_night_cost"
               + (f" WHERE {' AND '.join(w)}" if w else "") + (f" GROUP BY ALL ORDER BY value {plan.order.upper()}" if sel else ""))
        return sql
    else:
        where = _where(plan)
        extra = ", count(*) AS orders" if plan.metric not in ("orders",) else ""
        sql = f"SELECT {', '.join(sel_dims + [''])}{m['expr']} AS value{extra} FROM order_margin"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if dims:
        sql += f" GROUP BY {grp}"
        sql += " ORDER BY 1" if plan.dims[0] in natural else f" ORDER BY {order_col} {plan.order.upper()}"
    return sql


def fmt_value(v, fmt):
    if v is None:
        return "n/a"
    if fmt == "int":
        return f"{int(v):,}"
    if fmt == "inr":
        return f"-₹{abs(v):,.2f}" if v < 0 else f"₹{v:,.2f}"
    if fmt == "pct":
        return f"{v:.2f}%"
    if fmt == "num4":
        return f"{v:.4f}"
    return f"{v:,.2f}"


def describe(plan):
    parts = []
    if plan.period == "since":
        parts.append("since launch (28 Sep)")
    elif plan.period == "pre":
        parts.append("before launch")
    else:
        parts.append("all 16 weeks")
    f = plan.filters
    if "is_night" in f:
        parts.append("night orders" if f["is_night"] else "day orders")
    if "city" in f:
        parts.append(", ".join(f["city"]))
    if "experiment_group" in f:
        parts.append(f["experiment_group"].replace("_", " ") + " group")
    if "week_no" in f:
        parts.append(f"week {f['week_no']}")
    if plan.dims:
        parts.append("by " + ", ".join(DIMS[d]["alias"].replace("_", " ") for d in plan.dims))
    return parts


def summarise(plan, df):
    m = METRICS[plan.metric]
    if df.empty:
        return "No rows match that question."
    if "value" not in df.columns:
        return ""
    if plan.metric == "per_user" and set(df.get("experiment_group", [])) >= {"control", "free_delivery"} and "city" not in plan.dims:
        g = df.set_index("experiment_group")
        d = g["value"]
        raw = g["night_orders"] / g["assigned_users"]
        lift = 100 * (raw["free_delivery"] / raw["control"] - 1)
        return (f"Night orders per assigned user since launch: free delivery **{d['free_delivery']:.4f}** vs control "
                f"**{d['control']:.4f}**, a lift of **{lift:+.2f}%**.")
    if len(df) == 1 and not plan.dims:
        return f"{m['label']}, {'; '.join(describe(plan))}: **{fmt_value(df['value'].iloc[0], m['fmt'])}**."
    import pandas as pd
    key_cols = [c for c in df.columns if c != "value" and not pd.api.types.is_numeric_dtype(df[c])] or [df.columns[0]]
    numeric_key = pd.api.types.is_numeric_dtype(df[key_cols[0]])

    def label(r):
        return " / ".join((f"{c} {int(r[c]) if float(r[c]).is_integer() else r[c]}" if numeric_key else str(r[c])) for c in key_cols)

    rows = df.head(6)
    items = "; ".join(f"{label(r)}: {fmt_value(r['value'], m['fmt'])}" for _, r in rows.iterrows())
    lead = ""
    if plan.dims and plan.dims[0] not in ("week", "hour", "hour_band"):
        top = df.iloc[0]
        lead = f"{'Lowest' if plan.order == 'asc' else 'Highest'}: **{label(top)}** at {fmt_value(top['value'], m['fmt'])}. "
    return f"{m['label']} ({'; '.join(describe(plan))}). {lead}{items}{' …' if len(df) > 6 else ''}"
