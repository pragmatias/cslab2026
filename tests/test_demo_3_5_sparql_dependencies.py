"""Demo 3.5 - Does a SPARQL query on the projected Cube model answer "which metrics depend on payments"?

The oracle is Cube itself: for each measure the view commerce_metrics exposes, the SQL Cube generates
(/cubejs-api/v1/sql) reads gold.fct_payments or it does not. The SPARQL answer (property path
s:dependsOn*) must give the same verdict for every exposed measure.
Output: output/demo_3_5_sparql_dependencies.json.
"""
import json
from pathlib import Path

import clients

QUERY = Path("/lab/governance/queries/metrics_depending_on_payments.rq")


def test_metrics_depending_on_payments(output_dir):
    sparql_metrics = {r["metric"].rsplit("/", 1)[-1] for r in clients.sparql(QUERY.read_text())}
    meta = clients.requests.get(f"{clients.CUBE_API_URL}/cubejs-api/v1/meta",
                                headers={"Authorization": clients.cube_token("global")}, timeout=60).json()
    view = next(c for c in meta["cubes"] if c["name"] == "commerce_metrics")
    exposed = sorted(m["name"].split(".", 1)[1] for m in view["measures"])
    cube_of = {}  # measure name in the view -> "cube.measure" in the model, by the SPARQL graph
    graph = clients.sparql("""PREFIX s: <https://cslab.example/onto#>
        SELECT ?metric WHERE { ?metric a s:Metric }""")
    for g in graph:
        full = g["metric"].rsplit("/", 1)[-1]
        cube_of.setdefault(full.split(".", 1)[1], full)
    oracle, mismatches = {}, []
    for name in exposed:
        sql = clients.cube_generated_sql({"measures": [f"commerce_metrics.{name}"]})
        reads_payments = "fct_payments" in sql
        in_sparql = cube_of[name] in sparql_metrics
        oracle[name] = {"cube_sql_reads_fct_payments": reads_payments, "sparql_says_depends": in_sparql}
        if reads_payments != in_sparql:
            mismatches.append(name)
    result = {"sparql_metrics": sorted(sparql_metrics), "exposed_measures": oracle, "mismatches": mismatches}
    (output_dir / "demo_3_5_sparql_dependencies.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    assert not mismatches, result
