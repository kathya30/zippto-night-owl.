"""Accuracy check for Ask-the-data: each test question has expected numbers from the governed pipeline.
A question passes when every expected number appears in the returned table (within rounding)."""
import json
import sys

import pandas as pd

from ai import ask, llm
from pipeline import ROOT
from warehouse import build, schema_text


def hit(df, expected, tol=0.011):
    vals = pd.to_numeric(df.select_dtypes("number").to_numpy().ravel(), errors="coerce")
    return all(any(abs(v - e) <= max(tol, abs(e) * 1e-6) for v in vals if pd.notna(v)) for e in expected)


def run(routes=("offline",)):
    con = build()
    sch = schema_text(con)
    cases = json.loads((ROOT / "tests" / "ask_eval.json").read_text())
    rows = []
    for route in routes:
        for c in cases:
            try:
                r = ask.offline(c["q"], con) if route == "offline" else ask.with_claude(c["q"], con, sch)
                ok = bool(r.get("ok")) and hit(r["df"], c["expect"])
                sql = r.get("sql", "")
            except Exception as e:
                ok, sql = False, f"ERROR {e}"
            rows.append({"route": route, "question": c["q"], "pass": ok, "sql": sql})
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "outputs" / "ask_eval_results.csv", index=False)
    summary = df.groupby("route")["pass"].agg(["sum", "count"])
    print(df[["route", "question", "pass"]].to_string(index=False))
    print(summary)
    return df


if __name__ == "__main__":
    routes = ["offline"] + (["claude"] if llm.available() and "--claude" in sys.argv else [])
    run(routes)
