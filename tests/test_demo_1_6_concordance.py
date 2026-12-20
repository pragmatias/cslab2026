"""Demo 1.6 - net_revenue and aov_net read through eight paths equal the reference value (tests/truth.py).

Paths: SQL on gold (scenario A, the governed rule written by hand), Cube SQL API, Cube REST API,
Superset SQL Lab and Metabase native query (both on Cube's SQL API), Streamlit (its three modes,
run headless with streamlit.testing). Every value is written to output/demo_1_6_concordance.json,
gaps included; the assertion comes after the record.
"""
import json
from decimal import Decimal

import pytest
from streamlit.testing.v1 import AppTest

import clients
import truth
from cube_queries import cube_query

GOLD_SQL = """
SELECT sum(paid_amount - refunded_amount) FILTER (WHERE NOT is_internal_test),
       sum(paid_amount - refunded_amount) FILTER (WHERE NOT is_internal_test)
         / count(*) FILTER (WHERE NOT is_cancelled AND NOT is_internal_test)
FROM gold.fct_orders"""
# region: sql_api_query
SQL_API = "SELECT MEASURE(net_revenue) AS net_revenue, MEASURE(aov_net) AS aov_net FROM commerce_metrics"
# endregion: sql_api_query
STREAMLIT_APP = "/lab/streamlit/app.py"


def read_paths() -> dict[str, tuple]:
    paths = {}
    with clients.gold() as conn:
        paths["sql_gold"] = clients.query(conn, GOLD_SQL)[0]
    with clients.cube_sql() as conn:
        paths["cube_sql_api"] = clients.query(conn, SQL_API)[0]
    row = clients.cube_load(cube_query(["net_revenue", "aov_net"]))[0]
    paths["cube_rest"] = (row["commerce_metrics.net_revenue"], row["commerce_metrics.aov_net"])
    superset = clients.Superset()
    row = superset.sql(superset.database_id("cube-sql-api"), SQL_API)[0]
    paths["superset"] = (row["net_revenue"], row["aov_net"])
    metabase = clients.Metabase()
    paths["metabase"] = tuple(metabase.sql(metabase.database_id("cube-sql-api"), SQL_API)[0])
    app = AppTest.from_file(STREAMLIT_APP, default_timeout=300).run()
    from_app = {}
    for mode in app.radio[0].options:
        app.radio[0].set_value(mode).run()
        assert not app.exception, app.exception
        from_app[mode] = (app.metric[0].value, app.metric[1].value)
    for mode, values in from_app.items():
        paths["streamlit " + mode] = values
    return paths


def test_eight_paths_equal_ground_truth(output_dir):
    expected = (clients.cents(truth.net_revenue()), clients.cents(truth.aov_net()))
    paths = read_paths()
    record = {"truth": [str(v) for v in expected], "paths": {}}
    gaps = {}
    for name, (revenue, aov) in paths.items():
        got = (clients.cents(revenue), clients.cents(aov))
        record["paths"][name] = {"net_revenue": str(got[0]), "aov_net": str(got[1]),
                                   "gap": [str(g - e) for g, e in zip(got, expected)]}
        if got != expected:
            gaps[name] = got
    (output_dir / "demo_1_6_concordance.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                                                     encoding="utf-8")
    assert len(paths) == 8  # 5 paths + Streamlit in its 3 modes
    assert not gaps, f"paths away from the truth: {gaps}"
