import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai import guard  # noqa: E402
from pipeline import connect  # noqa: E402


@pytest.fixture(scope="module")
def con():
    c = connect(read_only=True)
    yield c
    c.close()


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def test_reconciliation_adds_up(con):
    rows = dict(con.execute("SELECT label, rows FROM reconciliation").fetchall())
    assert rows["Raw rows"] + rows["minus test rows"] + rows["minus duplicate rows"] \
        + rows["minus refund rows (netted onto orders)"] == rows["= real orders"]
    assert rows["  of which cancelled"] + rows["  of which delivered"] == rows["= real orders"]


def test_one_row_per_order(con):
    assert one(con, "SELECT count(*) - count(DISTINCT order_id) FROM orders_clean") == 0


def test_no_test_or_refund_rows_left(con):
    assert one(con, "SELECT count(*) FROM orders_clean WHERE order_id LIKE 'T%' OR order_id LIKE '%-R' OR customer_id = 'C_TEST_QA'") == 0


def test_cities_are_canonical_and_match_store(con):
    assert {r[0] for r in con.execute("SELECT DISTINCT city FROM orders_clean").fetchall()} == {
        "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert one(con, "SELECT count(*) FROM orders_clean o JOIN stores s USING (store_id) WHERE o.city <> s.city") == 0


def test_timestamps_in_window(con):
    lo, hi = con.execute("SELECT min(ts_ist), max(ts_ist) FROM orders_clean").fetchone()
    assert str(lo) >= "2026-08-03" and str(hi) < "2026-11-23"


def test_night_orders_only_at_night_stores_after_launch(con):
    assert one(con, "SELECT count(*) FROM delivered WHERE is_night AND (NOT night_enabled OR NOT since_launch)") == 0


def test_refunds_never_exceed_gmv(con):
    assert one(con, "SELECT count(*) FROM orders_clean WHERE refund_amount > gmv + 0.01 OR refund_amount < 0") == 0


def test_store_cost_fully_allocated(con):
    allocated = one(con, "SELECT sum(store_cost_alloc) FROM order_margin")
    total = one(con, "SELECT sum(night_store_cost) FROM store_night_cost")
    assert abs(allocated - total) < 1


def test_margin_identity(con):
    gap = one(con, """SELECT max(abs(contribution_margin - (0.22*(gmv-discount) + delivery_fee - rider_cost - packaging_cost - store_cost_alloc)))
                      FROM order_margin""")
    assert gap < 1e-6


def test_fee_policy_matches_experiment(con):
    rows = con.execute("""SELECT experiment_group, is_night, min(delivery_fee), max(delivery_fee)
                          FROM delivered WHERE since_launch GROUP BY 1, 2""").fetchall()
    fees = {(g, n): (a, b) for g, n, a, b in rows}
    assert fees[("free_delivery", True)] == (0, 0)
    assert fees[("control", True)] == (25, 25)
    assert fees[("control", False)] == (15, 15) and fees[("free_delivery", False)] == (15, 15)


def test_answers_file_has_all_12():
    ans = json.loads((ROOT / "outputs" / "answers_12.json").read_text())
    assert {a["id"] for a in ans} >= {f"Q{i}" for i in range(1, 13)}


def test_pandas_cross_check_passed():
    import pandas as pd
    df = pd.read_csv(ROOT / "outputs" / "validation_pandas_vs_sql.csv")
    assert df["match"].all()


@pytest.mark.parametrize("sql", [
    "DROP TABLE orders",
    "SELECT * FROM orders; DELETE FROM orders",
    "SELECT * FROM read_csv('data/raw/orders.csv')",
    "COPY orders TO 'x.csv'",
    "SELECT * FROM secret_table",
    "ATTACH 'x.db'",
])
def test_guard_blocks_unsafe_sql(sql):
    with pytest.raises(guard.UnsafeSQL):
        guard.check(sql)


def test_guard_allows_ctes_and_adds_limit():
    s = guard.check("WITH x AS (SELECT city FROM orders) SELECT * FROM x")
    assert s.endswith("LIMIT 500")


def test_sandbox_blocks_file_access():
    from warehouse import build
    c = build()
    with pytest.raises(Exception):
        c.execute("SELECT * FROM read_csv('data/raw/orders.csv')").fetchall()


def test_claude_route_plumbing_with_a_stub(monkeypatch):
    """Exercise the Claude route end to end without calling the API: SQL is guarded, run, and the answer is grounded."""
    from ai import ask, llm
    from warehouse import build, schema_text
    con = build()
    replies = iter([
        ({"sql": "SELECT city, round(avg(gmv), 2) AS aov FROM order_margin WHERE is_night AND since_launch GROUP BY 1 ORDER BY 1",
          "assumptions": ["since launch"], "answerable": True}, {}),
        ({"answer": "Night AOV is highest in Hyderabad at ₹478.21 and lowest in Gurugram at ₹999.99."}, {}),
    ])
    monkeypatch.setattr(llm, "structured", lambda *a, **k: next(replies))
    res = ask.with_claude("Night AOV by city", con, schema_text(con))
    assert res["ok"] and len(res["df"]) == 4
    assert 999.99 in res["ungrounded_numbers"] and 478.21 not in res["ungrounded_numbers"]


def test_claude_route_rejects_unsafe_sql(monkeypatch):
    from ai import ask, guard, llm
    from warehouse import build, schema_text
    con = build()
    monkeypatch.setattr(llm, "structured", lambda *a, **k: ({"sql": "DROP TABLE orders", "assumptions": [], "answerable": True}, {}))
    with pytest.raises(guard.UnsafeSQL):
        ask.with_claude("delete everything", con, schema_text(con))
