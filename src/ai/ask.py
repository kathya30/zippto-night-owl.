"""Ask the data: plain-English question -> SQL -> answer.
Route 1 (always available): the offline semantic engine (src/ai/semantic.py).
Route 2 (when ANTHROPIC_API_KEY is set): Claude writes DuckDB SQL from the schema and the governed metric
definitions; the SQL is checked by src/ai/guard.py, run in the sandboxed warehouse, repaired once on error,
and the written answer is checked so that every number in it appears in the result table."""
import json
import re
from pathlib import Path

import pandas as pd

from ai import guard, llm, semantic

ROOT = Path(__file__).resolve().parents[2]

GLOSSARY = """Business definitions (use exactly these):
- Night = orders placed 00:00-04:00 IST: column is_night. Everything else is day.
- Since launch = ts_ist >= TIMESTAMP '2026-09-28 00:00:00' (column since_launch is the same flag). Week 9 is launch week.
- Delivered orders only for GMV, AOV, on-time, margin: use table order_margin (already delivered-only).
- Net GMV = gmv - refund_amount. Refund rate = 100 * sum(refund_amount) / sum(gmv).
- On-time = delivered_minutes <= promised_minutes.
- Net revenue = 22% x (gmv - discount) + delivery_fee. contribution_margin = net revenue - rider_cost - packaging_cost - store_cost_alloc.
  margin_before_store_cost excludes the night store cost. Night store cost is Rs 2,300 per night-enabled store per night since launch,
  spread over that store-night's orders (store_night_cost table holds every store-night, including any with zero orders).
- Experiment: experiment.experiment_group is 'free_delivery' or 'control'. Night orders per assigned user divides night orders
  since launch by ALL assigned users in the group (LEFT JOIN from experiment).
- Repeat rate = share of customers with 2+ orders in the slice.
- Cities: Bengaluru, Mumbai, Gurugram, Hyderabad."""

SQL_SCHEMA = {
    "type": "object",
    "properties": {
        "sql": {"type": "string", "description": "One DuckDB SELECT query"},
        "assumptions": {"type": "array", "items": {"type": "string"}},
        "answerable": {"type": "boolean"},
    },
    "required": ["sql", "assumptions", "answerable"],
    "additionalProperties": False,
}
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
    "additionalProperties": False,
}


def few_shots():
    path = ROOT / "outputs" / "answers_12.json"
    if not path.exists():
        return ""
    rows = json.loads(path.read_text())[:12]
    return "\n\n".join(f"Q: {r['question']}\nSQL:\n{r['sql']}" for r in rows if r["id"] in ("Q2", "Q5", "Q7", "Q8", "Q12"))


def numbers_in(text):
    return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", text) if re.search(r"\d", x)]


def grounded(text, df, tol=0.006):
    """Every number in the model's answer must appear in the result table (allowing rounding and % / count forms)."""
    pool = set()
    for v in df.select_dtypes("number").to_numpy().ravel():
        if pd.notna(v):
            pool.update({round(float(v), 0), round(float(v), 1), round(float(v), 2), round(abs(float(v)), 2),
                         round(float(v) / 100000, 2), round(float(v) / 10000000, 2)})
    for col in df.columns:
        for v in df[col].astype(str):
            for n in numbers_in(v):
                pool.add(round(n, 2))
    bad = []
    for n in numbers_in(text):
        if n in (0, 1, 2, 3, 4, 8, 12, 16, 22, 24, 25, 28, 2026, 2300) or any(abs(n - p) <= max(tol, abs(p) * 1e-4) for p in pool):
            continue
        bad.append(n)
    return bad


def offline(question, con):
    plan = semantic.parse(question)
    if plan is None:
        return {"route": "offline", "ok": False,
                "message": "I couldn't map that to a known metric. Try words like orders, net GMV, AOV, on-time, margin, refund rate, repeat rate or lift."}
    sql = semantic.to_sql(plan)
    df = con.execute(guard.check(sql)).df()
    return {"route": "offline", "ok": True, "sql": sql, "df": df, "answer": semantic.summarise(plan, df),
            "assumptions": semantic.describe(plan) + plan.notes}


def with_claude(question, con, schema_text):
    system = ("You are a careful analytics engineer for Zippto, a 10-minute grocery app. Write ONE DuckDB SELECT query "
              "that answers the user's question from the tables below. Never modify data. Prefer the governed definitions. "
              "If the question cannot be answered from these tables, set answerable=false and explain in assumptions.\n\n"
              f"{schema_text}\n\n{GLOSSARY}\n\nWorked examples:\n{few_shots()}")
    out, meta = llm.structured(system, question, SQL_SCHEMA)
    if not out.get("answerable", True):
        return {"route": "claude", "ok": False, "message": "; ".join(out.get("assumptions", [])) or "Not answerable from this data.",
                "meta": meta}
    sql = out["sql"]
    try:
        df = con.execute(guard.check(sql)).df()
    except Exception as e:
        repair, meta2 = llm.structured(system, f"{question}\n\nYour previous SQL failed:\n{sql}\nError: {e}\nReturn a corrected query.",
                                       SQL_SCHEMA)
        sql = repair["sql"]
        df = con.execute(guard.check(sql)).df()
        out["assumptions"] = repair.get("assumptions", [])
    table = df.head(30).to_csv(index=False)
    ans, _ = llm.structured(
        "Answer the question in 1-3 plain sentences using ONLY numbers that appear in the result table. "
        "Use ₹ for money. Do not add numbers that are not in the table.",
        f"Question: {question}\nSQL:\n{sql}\nResult table (CSV):\n{table}", ANSWER_SCHEMA)
    text = ans["answer"]
    bad = grounded(text, df)
    return {"route": "claude", "ok": True, "sql": sql, "df": df, "answer": text, "assumptions": out.get("assumptions", []),
            "ungrounded_numbers": bad, "meta": meta}


def ask(question, con, schema_text=None, prefer="auto"):
    if prefer != "offline" and llm.available():
        try:
            return with_claude(question, con, schema_text)
        except Exception as e:
            res = offline(question, con)
            res["fallback_reason"] = str(e)
            return res
    return offline(question, con)
