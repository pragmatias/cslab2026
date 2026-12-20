"""Demo 1.2 - The rule written once in Cube: one SQL query, two SQL API users, the reference value.

The query a BI tool sends is run on the view commerce_metrics as cube_global and as cube_manager_fr.
The rule (net_revenue, net_order_count, aov_net) is the same YAML for both; the view's access policy
narrows manager_fr to France. The members the view exposes are read from /cubejs-api/v1/meta.
Each value is set next to tests/truth.py. Replayed by tests/test_demo_1_2_rule_once.py.
"""
import json
from pathlib import Path

import requests

import clients
import truth
from truth import Filter

# region: sql_api_query
SQL = "SELECT MEASURE(net_revenue) AS net_revenue, MEASURE(aov_net) AS aov_net FROM commerce_metrics"
# endregion: sql_api_query
USERS = {"cube_global": Filter(), "cube_manager_fr": Filter(country="FR")}


def view_members() -> list[str]:
    """Measures and dimensions of commerce_metrics, as Cube lists them for the global profile."""
    r = requests.get(f"{clients.CUBE_API_URL}/cubejs-api/v1/meta",
                     headers={"Authorization": clients.cube_token("global")}, timeout=60)
    r.raise_for_status()
    view = next(c for c in r.json()["cubes"] if c["name"] == "commerce_metrics")
    return sorted(m["name"].split(".", 1)[1] for kind in ("measures", "dimensions") for m in view.get(kind, []))


def run(output: Path) -> dict:
    result = {"query": SQL, "users": {}, "view_members": view_members()}
    for user, f in USERS.items():
        with clients.cube_sql(user) as conn:
            revenue, aov = clients.query(conn, SQL)[0]
        result["users"][user] = {
            "net_revenue": str(clients.cents(revenue)), "aov_net": str(clients.cents(aov)),
            "truth": {"net_revenue": str(clients.cents(truth.net_revenue(f))), "aov_net": str(clients.cents(truth.aov_net(f)))},
        }
    (output / "demo_1_2_rule_once.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path("/lab/output")), indent=2, ensure_ascii=False))
