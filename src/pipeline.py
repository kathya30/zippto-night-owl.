import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "zippto.duckdb"
SQL_FILES = ["01_staging.sql", "02_clean.sql", "03_unit_economics.sql", "04_data_quality.sql", "06_policy.sql"]


def connect(read_only=False):
    return duckdb.connect(str(DB), read_only=read_only)


def run():
    import os
    os.chdir(ROOT)
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    for name in SQL_FILES:
        t = time.time()
        con.execute((ROOT / "sql" / name).read_text())
        print(f"ran sql/{name} in {time.time() - t:.1f}s")
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    for t in ["dq_log", "ue_by_band", "ue_by_city_band", "density_by_city", "policy_by_city", "policy_grid", "reconciliation"]:
        con.table(t).df().to_csv(out / f"{t}.csv", index=False)
    clean = ROOT / "data" / "clean"
    clean.mkdir(parents=True, exist_ok=True)
    con.execute(f"""COPY (SELECT order_id, customer_id, store_id, city, ts_ist, order_date, hour_ist, is_night,
                         since_launch, week_no, hour_band, status, gmv, discount, delivery_fee, promo_code,
                         promised_minutes, delivered_minutes, refund_amount, experiment_group, night_enabled
                  FROM orders_clean) TO '{clean / 'orders_clean.parquet'}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"""COPY (SELECT order_id, customer_id, store_id, city, ts_ist, order_date, hour_ist, is_night,
                         since_launch, week_no, hour_band, gmv, discount, delivery_fee, promo_code,
                         promised_minutes, delivered_minutes, refund_amount, experiment_group,
                         net_revenue, rider_cost, packaging_cost, store_cost_alloc,
                         margin_before_store_cost, contribution_margin
                  FROM order_margin) TO '{clean / 'order_margin.parquet'}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"COPY store_night_cost TO '{clean / 'store_night_cost.parquet'}' (FORMAT parquet)")
    con.close()


if __name__ == "__main__":
    sys.exit(run())
