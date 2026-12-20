"""Demo 1.5 - Superset 6.1.0 and Metabase v0.65.8 connect to Cube's SQL API as to a PostgreSQL database;
authentication goes through checkSqlAuth (cube/cube.js); a query on net_revenue returns the truth.

Recorded in output/demo_1_5_bi_sql_api.json.
"""
import json

import psycopg2
import pytest

import clients
import truth

SQL = "SELECT MEASURE(net_revenue) AS net_revenue FROM commerce_metrics"


# region: bi_reads
def test_superset_and_metabase_read_the_truth_through_the_sql_api(output_dir):
    expected = clients.cents(truth.net_revenue())
    superset = clients.Superset()
    from_superset = clients.cents(superset.sql(superset.database_id("cube-sql-api"), SQL)[0]["net_revenue"])
    metabase = clients.Metabase()
    from_metabase = clients.cents(metabase.sql(metabase.database_id("cube-sql-api"), SQL)[0][0])
    rejected = {}
    for user, password in [("cube_global", "wrong-password"), ("unknown_user", "whatever")]:
        with pytest.raises(psycopg2.OperationalError) as err:
            clients.cube_sql(user, password)
        rejected[user] = str(err.value).strip().splitlines()[-1]
    (output_dir / "demo_1_5_bi_sql_api.json").write_text(json.dumps({
        "truth": str(expected), "superset": str(from_superset), "metabase": str(from_metabase),
        "rejected": rejected}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert from_superset == expected
    assert from_metabase == expected
# endregion: bi_reads
