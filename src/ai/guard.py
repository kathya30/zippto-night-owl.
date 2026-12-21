"""SQL guardrails for model-written queries: one read-only SELECT over known tables, with a row cap."""
import re

from warehouse import TABLES

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|create|alter|copy|attach|detach|pragma|install|load|export|import|call|set|"
    r"reset|checkpoint|vacuum|grant|truncate|replace\s+into|read_csv\w*|read_parquet|read_json\w*|glob|"
    r"read_text|read_blob|httpfs|getenv)\b", re.I)
CTE_NAMES = re.compile(r"(?:\bwith\b|,)\s*([a-z_][a-z0-9_]*)\s+as\s*\(", re.I)
REFS = re.compile(r"\b(?:from|join)\s+([a-z_][a-z0-9_\.]*)", re.I)


class UnsafeSQL(ValueError):
    pass


def strip_comments(sql):
    sql = re.sub(r"--[^\n]*", "", sql)
    return re.sub(r"/\*.*?\*/", "", sql, flags=re.S).strip()


def check(sql, max_rows=500):
    s = strip_comments(sql).rstrip(";").strip()
    if not s:
        raise UnsafeSQL("Empty query.")
    if ";" in s:
        raise UnsafeSQL("Only one statement is allowed.")
    if not re.match(r"^(select|with)\b", s, re.I):
        raise UnsafeSQL("Only SELECT queries are allowed.")
    m = FORBIDDEN.search(s)
    if m:
        raise UnsafeSQL(f"Keyword or function not allowed: {m.group(0)}")
    ctes = {c.lower() for c in CTE_NAMES.findall(s)}
    for ref in REFS.findall(s):
        name = ref.lower()
        if name in ctes or name in TABLES or name.startswith("("):
            continue
        if name in {"range", "unnest", "generate_series", "lateral"}:
            continue
        raise UnsafeSQL(f"Unknown table: {ref}")
    if not re.search(r"\blimit\s+\d+\s*$", s, re.I):
        s = f"SELECT * FROM ({s}) AS q LIMIT {max_rows}"
    return s
