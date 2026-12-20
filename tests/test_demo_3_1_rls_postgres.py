"""Demo 3.1 - Scenario A security: PostgreSQL row-level security, column privileges and a masking view.

Read as role_manager_fr (NOSUPERUSER, NOBYPASSRLS), the gold returns only country = 'FR', refuses
the column unit_cost, and exposes customer_email only through a view that masks it. The view is
created with security_invoker = true: the contrast is a view without that option, which runs with
the rights of its owner and shows every country to the same reader. The counts are compared with
tests/truth.py (the raw files), never with another query on the gold. Recorded in output/demo_3_1_rls_postgres.json.
"""
import json

import psycopg2

import clients
import truth

# region: invoker_contrast
OWNER_VIEW = "gold.zz_c69_view_owner"
OWNER_VIEW_SQL = f"CREATE VIEW {OWNER_VIEW} AS SELECT order_id, country FROM gold.fct_orders"
# endregion: invoker_contrast


def _error(conn, sql: str) -> str:
    conn.rollback()
    try:
        clients.query(conn, sql)
    except psycopg2.Error as e:
        conn.rollback()
        return f"{type(e).__name__}: {e.pgerror.strip().splitlines()[0]}"
    raise AssertionError(f"no error for: {sql}")


def test_manager_fr_sees_only_fr_and_no_cost_column(output_dir):
    orders, _, _ = truth.data()
    total = len(orders)
    fr = sum(1 for o in orders.values() if o["country"] == "FR")
    with clients.gold("role_manager_fr") as mgr, clients.gold("role_global") as glb:
        mgr_rows = clients.query(mgr, "SELECT count(*), count(DISTINCT country), min(country) FROM gold.fct_orders")[0]
        glb_rows = clients.query(glb, "SELECT count(*), count(DISTINCT country) FROM gold.fct_orders")[0]
        cost = _error(mgr, "SELECT unit_cost FROM gold.fct_order_items LIMIT 1")
        email = _error(mgr, "SELECT customer_email FROM gold.dim_customers LIMIT 1")
        masked = clients.query(mgr, "SELECT customer_email, count(*) FROM gold.v_customers_masked GROUP BY 1")
        masked_countries = clients.query(mgr, "SELECT DISTINCT country FROM gold.v_customers_masked")
        reloptions = clients.query(glb, "SELECT reloptions FROM pg_class WHERE oid = 'gold.v_customers_masked'::regclass")[0][0]
    assert mgr_rows == (fr, 1, "FR") and fr < total
    assert glb_rows == (total, 4)
    assert "permission denied" in cost
    assert "permission denied" in email
    assert [r[0] for r in masked] == ["***@redacted"] and [r[0] for r in masked_countries] == ["FR"]
    assert reloptions == ["security_invoker=true"]
    result = {
        "orders_truth": {"total": total, "FR": fr},
        "role_manager_fr": {"fct_orders_rows": mgr_rows[0], "distinct_countries": mgr_rows[1],
                            "unit_cost": cost, "customer_email_table": email,
                            "customer_email_seen": [r[0] for r in masked],
                            "customers_visible_through_view": masked[0][1]},
        "role_global": {"fct_orders_rows": glb_rows[0], "distinct_countries": glb_rows[1]},
        "masked_view_reloptions": reloptions,
    }
    (output_dir / "demo_3_1_rls_postgres.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


def test_view_without_security_invoker_bypasses_rls(output_dir):
    owner = clients.gold("dbt_owner")
    owner.autocommit = True
    try:
        with owner.cursor() as cur:
            cur.execute(f"DROP VIEW IF EXISTS {OWNER_VIEW}")
            cur.execute(OWNER_VIEW_SQL)
            cur.execute(f"GRANT SELECT ON {OWNER_VIEW} TO role_manager_fr")
        with clients.gold("role_manager_fr") as mgr:
            n, countries = clients.query(mgr, f"SELECT count(*), count(DISTINCT country) FROM {OWNER_VIEW}")[0]
    finally:
        with owner.cursor() as cur:
            cur.execute(f"DROP VIEW IF EXISTS {OWNER_VIEW}")
        owner.close()
    orders, _, _ = truth.data()
    assert (n, countries) == (len(orders), 4), "a view without security_invoker should show every country"
    path = output_dir / "demo_3_1_rls_postgres.json"
    result = json.loads(path.read_text()) if path.exists() else {}
    result["view_without_security_invoker"] = {"rows_seen_by_role_manager_fr": n, "distinct_countries": countries}
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
