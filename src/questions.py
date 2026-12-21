import json
import re
from pathlib import Path

import pandas as pd

from pipeline import ROOT, connect

QFILE = ROOT / "sql" / "05_questions.sql"
OUT = ROOT / "outputs" / "questions"


def parse_blocks(text):
    blocks, current = [], None
    for line in text.splitlines():
        m = re.match(r"--\s*@(Q\d+b?):\s*(.*)", line)
        if m:
            current = {"id": m.group(1), "title": m.group(2).strip(), "sql": []}
            blocks.append(current)
        elif current is not None:
            current["sql"].append(line)
    for b in blocks:
        b["sql"] = "\n".join(b["sql"]).strip()
    return blocks


def rs(v):
    return f"-₹{abs(v):,.2f}" if v < 0 else f"₹{v:,.2f}"


def headline(qid, df):
    r = df.to_dict("records")
    if qid == "Q1":
        return f"{r[0]['delivered_orders']:,}"
    if qid == "Q2":
        return " · ".join(f"{x['rank']}. {x['city']} {rs(x['net_gmv'])} (₹{x['net_gmv'] / 1e7:.2f} Cr)" for x in r)
    if qid == "Q3":
        return f"{r[0]['night_share_pct']}% ({r[0]['night_orders']:,} of {r[0]['all_orders']:,})"
    if qid == "Q4":
        return " · ".join(f"{x['band']} ₹{x['aov']:,.2f}" for x in r)
    if qid == "Q5":
        return " · ".join(f"{x['band']} {x['on_time_pct']}%" for x in r)
    if qid == "Q6":
        return " · ".join(f"{x['band']} {rs(x['cm_per_order'])}" for x in r)
    if qid == "Q7":
        return f"{r[0]['city']} ({rs(r[0]['cm_per_night_order'])} per night order; next {r[1]['city']} {rs(r[1]['cm_per_night_order'])})"
    if qid == "Q8":
        return f"{r[0]['night_repeat_rate_pct']}% ({r[0]['repeat_customers']:,} of {r[0]['night_customers']:,})"
    if qid == "Q9":
        return " · ".join(f"{x['band']} {x['refund_rate_pct']}%" for x in r)
    if qid == "Q10":
        return f"{r[0]['duplicate_rows_removed']:,} ({r[0]['same_system']:,} same-system + {r[0]['cross_system']:,} cross-system)"
    if qid == "Q11":
        return f"{r[0]['utc_rows']:,} of {r[0]['raw_rows']:,}"
    if qid == "Q12":
        d = {x["experiment_group"]: x for x in r}
        return (f"Free delivery {d['free_delivery']['night_orders_per_user']} · Control {d['control']['night_orders_per_user']}"
                f" · Lift +{d['free_delivery']['lift_vs_control_pct']}%")
    if qid == "Q6b":
        return " · ".join(f"{x['band']}: refund lowers goods margin {rs(x['cm_refund_lowers_goods_margin'])}, "
                          f"full cash loss {rs(x['cm_refund_full_cash_loss'])}" for x in r)
    return ""


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)
    rows = []
    for b in parse_blocks(QFILE.read_text()):
        df = con.execute(b["sql"]).df()
        df.to_csv(OUT / f"{b['id']}.csv", index=False)
        rows.append({"id": b["id"], "question": b["title"], "answer": headline(b["id"], df), "sql": b["sql"]})
        print(f"{b['id']}: {rows[-1]['answer']}")
    pd.DataFrame(rows).to_csv(ROOT / "outputs" / "answers_12.csv", index=False)
    (ROOT / "outputs" / "answers_12.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    con.close()


if __name__ == "__main__":
    run()
