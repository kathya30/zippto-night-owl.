"""Read-only, in-memory analytics warehouse built from the cleaned parquet files.
Used by the dashboard and by the Ask-the-data engine. External file access is switched off
after loading, so any SQL run against it can only see these tables."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
RAW = ROOT / "data" / "raw"

TABLES = {
    "orders": "All real orders after cleaning (delivered and cancelled), one row per order.",
    "order_margin": "Delivered orders only, with every cost line and the contribution margin.",
    "store_night_cost": "Every night-enabled store x night since launch, with its order count and Rs 2,300 cost.",
    "experiment": "Each customer's experiment group (free_delivery or control) and city.",
    "stores": "28 stores, their city and whether they run night service.",
}


def build(sandbox=True):
    con = duckdb.connect(":memory:")
    con.execute(f"CREATE TABLE orders AS SELECT * FROM read_parquet('{CLEAN / 'orders_clean.parquet'}')")
    con.execute(f"CREATE TABLE order_margin AS SELECT * FROM read_parquet('{CLEAN / 'order_margin.parquet'}')")
    con.execute(f"CREATE TABLE store_night_cost AS SELECT * FROM read_parquet('{CLEAN / 'store_night_cost.parquet'}')")
    con.execute(f"""CREATE TABLE experiment AS
        SELECT e.customer_id, e.experiment_group, c.city, c.signup_date
        FROM read_csv('{RAW / 'experiment_assignment.csv'}') e
        JOIN read_csv('{RAW / 'customers.csv'}') c USING (customer_id)""")
    con.execute(f"CREATE TABLE stores AS SELECT * FROM read_csv('{RAW / 'stores.csv'}')")
    if sandbox:
        con.execute("SET enable_external_access = false")
        con.execute("SET lock_configuration = true")
    return con


def schema_text(con):
    lines = []
    for t, desc in TABLES.items():
        cols = con.execute(f"DESCRIBE {t}").fetchall()
        lines.append(f"TABLE {t} -- {desc}")
        lines.append("  " + ", ".join(f"{c[0]} {c[1]}" for c in cols))
    return "\n".join(lines)
