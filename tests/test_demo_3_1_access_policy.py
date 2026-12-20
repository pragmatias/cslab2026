"""Demo 3.1 - Scenario B security: an access_policy on the view commerce_metrics (Cube v1.8.37).

Group manager_fr: row_level on country (from the security context), unit_cost outside member_level
(refused), customer_email outside member_level but inside member_masking (masked value). Group
global: every member. Both paths are read: the REST API (JWT payload = security context) and the
SQL API (checkSqlAuth in cube.js). Expected counts come from tests/truth.py. What each path returns
for a refused or masked member is recorded as observed. Output: output/demo_3_1_access_policy.json.
"""
import json

import psycopg2
import requests

import clients
import truth
from truth import Filter

V = "commerce_metrics"


def rest(profile: str, q: dict):
    try:
        return {"status": "ok", "data": clients.cube_load(q, profile=profile, retries=20)}
    except (RuntimeError, requests.RequestException) as e:
        return {"status": "error", "message": str(e)[:300]}


def sql(user: str, statement: str):
    conn = clients.cube_sql(user)
    try:
        return {"status": "ok", "rows": clients.query(conn, statement)}
    except psycopg2.Error as e:
        return {"status": "error", "message": (e.pgerror or str(e)).strip().splitlines()[0][:300]}
    finally:
        conn.close()


def test_access_policy_rest_and_sql_api(output_dir):
    fr = truth.net_order_count(Filter(country="FR"))
    total = truth.net_order_count()
    by_country = {"measures": [f"{V}.net_order_count"], "dimensions": [f"{V}.country"]}
    r = {
        "rest": {
            "global/country": rest("global", by_country),
            "manager_fr/country": rest("manager_fr", by_country),
            "global/unit_cost": rest("global", {"dimensions": [f"{V}.unit_cost"], "limit": 1}),
            "manager_fr/unit_cost": rest("manager_fr", {"dimensions": [f"{V}.unit_cost"], "limit": 1}),
            "manager_fr/customer_email": rest("manager_fr", {"dimensions": [f"{V}.customer_email"], "limit": 3}),
            "global/customer_email": rest("global", {"dimensions": [f"{V}.customer_email"], "limit": 1}),
        },
        "sql_api": {
            "global/country": sql("cube_global", f"SELECT country, MEASURE(net_order_count) FROM {V} GROUP BY 1 ORDER BY 1"),
            "manager_fr/country": sql("cube_manager_fr", f"SELECT country, MEASURE(net_order_count) FROM {V} GROUP BY 1 ORDER BY 1"),
            "global/unit_cost": sql("cube_global", f"SELECT unit_cost FROM {V} GROUP BY 1 LIMIT 1"),
            "manager_fr/unit_cost": sql("cube_manager_fr", f"SELECT unit_cost FROM {V} GROUP BY 1 LIMIT 1"),
            "manager_fr/customer_email": sql("cube_manager_fr", f"SELECT customer_email FROM {V} GROUP BY 1 LIMIT 3"),
        },
        "truth": {"net_order_count_FR": fr, "net_order_count_total": total},
    }
    (output_dir / "demo_3_1_access_policy.json").write_text(json.dumps(r, indent=2, ensure_ascii=False, default=str) + "\n")

    key = f"{V}.net_order_count"
    g = {d[f"{V}.country"]: int(d[key]) for d in r["rest"]["global/country"]["data"]}
    m = {d[f"{V}.country"]: int(d[key]) for d in r["rest"]["manager_fr/country"]["data"]}
    assert sum(g.values()) == total and g["FR"] == fr
    assert m == {"FR": fr}
    sg = {c: int(n) for c, n in r["sql_api"]["manager_fr/country"]["rows"]}
    assert sg == {"FR": fr}
    assert r["rest"]["global/unit_cost"]["status"] == "ok" and r["sql_api"]["global/unit_cost"]["status"] == "ok"
    assert r["rest"]["manager_fr/unit_cost"]["status"] == "error"
    assert r["sql_api"]["manager_fr/unit_cost"]["status"] == "error"
    mails = {d[f"{V}.customer_email"] for d in r["rest"]["manager_fr/customer_email"]["data"]}
    assert mails == {"***@redacted"}
    assert {row[0] for row in r["sql_api"]["manager_fr/customer_email"]["rows"]} == {"***@redacted"}
    assert all("@" in d[f"{V}.customer_email"] and d[f"{V}.customer_email"] != "***@redacted"
               for d in r["rest"]["global/customer_email"]["data"])
