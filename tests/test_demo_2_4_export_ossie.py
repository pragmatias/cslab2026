"""Demo 2.4 - dbt-core 1.12.8 reads the Ossie document in dbt/project/osi/ and writes target/osi_document.json.

The pipeline (profile data) copies the artifact to data/dbt-artifacts/. The test compares the
authored document with the exported one (datasets, metrics, expressions), then runs each
single-dataset expression, authored and exported, verbatim on gold. Recorded in
output/demo_2_4_export_ossie.json; the exported document itself in output/demo_2_4_osi_document.json.
"""
import json
import os
from pathlib import Path

import psycopg2

import clients
import truth

AUTHORED = Path("/lab/osi/cslab_commerce.json")
EXPORTED = Path("/data/dbt-artifacts/osi_document.json")

# One dataset per expression: the metric, the gold table (aliased with its Ossie name), the truth.
SINGLE = {
    "items_gross_revenue": ("order_items", "fct_order_items", truth.items_gross_revenue),
    "shipping_revenue": ("orders", "fct_orders", truth.shipping_revenue),
    "collected_amount": ("payments", "fct_payments", truth.collected_amount),
    "net_revenue": ("payments", "fct_payments", truth.net_revenue),
}


def expressions(doc: dict) -> dict[str, str]:
    return {m["name"]: m["expression"]["dialects"][0]["expression"] for m in doc["semantic_model"][0]["metrics"]}


# region: run_expression
def run_expression(conn, dataset: str, table: str, expression: str):
    """Run an Ossie expression verbatim on the gold table aliased with its dataset name."""
    try:
        return "ok", clients.query(conn, f"SELECT {expression} FROM gold.{table} AS {dataset}")[0][0]
    except psycopg2.Error as exc:
        conn.rollback()
        return "error", exc.pgerror.strip().splitlines()[0]
# endregion: run_expression


def test_dbt_reads_osi_and_writes_osi_document(output_dir):
    authored, exported = json.loads(AUTHORED.read_text()), json.loads(EXPORTED.read_text())
    a_model, e_model = authored["semantic_model"][0], exported["semantic_model"][0]
    a_expr, e_expr = expressions(authored), expressions(exported)

    report = {
        "written_version": authored["version"], "exported_version": exported["version"],
        "written_datasets": [d["name"] for d in a_model["datasets"]],
        "exported_datasets": [d["name"] for d in e_model["datasets"]],
        "written_relations": len(a_model["relationships"]), "exported_relations": len(e_model["relationships"]),
        "written_metrics": list(a_expr), "exported_metrics": list(e_expr),
        "expression_unchanged_after_export": {n: a_expr[n] == e_expr.get(n) for n in a_expr},
        "expressions": {},
    }
    conn = clients.gold()
    with conn:
        for name, (dataset, table, truth_fn) in SINGLE.items():
            expected = clients.cents(truth_fn())
            entry = {}
            for label, expression in (("written", a_expr[name]), ("exported", e_expr[name])):
                status, value = run_expression(conn, dataset, table, expression)
                entry[label] = {"expression": expression, "execution": status,
                                "value": str(clients.cents(value)) if status == "ok" else value,
                                "equals_truth": status == "ok" and clients.cents(value) == expected}
            report["expressions"][name] = entry
    (output_dir / "demo_2_4_export_ossie.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output_dir / "demo_2_4_osi_document.json").write_text(json.dumps(exported, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # What the demo states: dbt read the document and wrote the artifact, version and datasets intact.
    assert exported["version"] in ("0.1.0", "0.1.1")
    assert report["exported_datasets"] == report["written_datasets"]
    assert set(a_expr) <= set(e_expr)
    # Observed on dbt-core 1.12.8: the exported expression wraps the authored aggregate in a second one, which PostgreSQL refuses.
    assert all(e["exported"]["execution"] == "error" and "nested" in e["exported"]["value"]
               for e in report["expressions"].values()), report["expressions"]
    # What the lab checks besides: the authored expressions are right on gold.
    assert all(e["written"]["equals_truth"] for e in report["expressions"].values()), report["expressions"]
