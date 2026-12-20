"""Demo 3.3 - Does OpenMetadata 2.1.1 (documented for dbt 1.2 to 1.9) ingest the artefacts of dbt-core 1.12.8?

The ingestion itself is run before the tests (docker compose --profile governance-run run --rm om-ingest,
see validate.sh). The test reads its exit codes, then queries the catalogue: the gold tables found, the
lineage edges between them, the tags on each table, and the warnings of the dbt workflow. The dbt project
declares no tags: the tags found are the PostgreSQL RLS policies the Postgres workflow ingests
(classification PostgresPolicyTags), recorded with their full name, not asserted. It also reads what the
manifest documents (model and column descriptions, owner in meta.openmetadata.owner, data tests from
run_results.json) and what reached the catalogue: every described model is described in the catalogue,
the owner given by e-mail resolves to the OpenMetadata user (admin), and each table carries exactly the dbt
tests attached to its model (13 on 5 tables). The status of each test case is recorded, not asserted.
Output: output/demo_3_3_ingestion_dbt.json. A failure is recorded, never forced to pass.
"""
import json
import re
from pathlib import Path

import requests

import clients

DBT_ARTEFACTS = Path("/data/dbt-artifacts")
SERVICE = "cslab_warehouse.warehouse.gold"


OWNER_USER = "admin"  # the user whose e-mail, admin@cslab.org, is the owner written in schema.yml


def catalog_test_cases(om, fqn: str):
    """Test cases attached to a table with their last status, or the HTTP error as text."""
    try:
        body = om.get("dataQuality/testCases", entityLink=f"<#E::table::{fqn}>", includeAllTests="true",
                      fields="testCaseResult", limit=100)
    except requests.HTTPError as e:
        return f"HTTP {e.response.status_code}"
    return {t["name"]: (t.get("testCaseResult") or {}).get("testCaseStatus") for t in body.get("data", [])}


def test_dbt_artefacts_ingested(output_dir):
    runs = json.loads((output_dir / "demo_3_3_ingestion_runs.json").read_text())
    manifest = json.loads((DBT_ARTEFACTS / "manifest.json").read_text())
    nodes = {n["name"]: n for n in manifest["nodes"].values()
             if n["resource_type"] == "model" and n["schema"] == "gold"}
    models = set(nodes)
    documented = {name for name, n in nodes.items() if n.get("description")}
    dbt_tests = {name: [] for name in nodes}
    for n in manifest["nodes"].values():
        model = (n.get("attached_node") or "").rsplit(".", 1)[-1]
        if n["resource_type"] == "test" and model in dbt_tests:
            dbt_tests[model].append(n["name"])

    om = clients.OpenMetadata()
    tables = om.get("tables", database="cslab_warehouse.warehouse", limit=100, fields="tags,owners,columns")["data"]
    gold = {t["name"]: t for t in tables if t["fullyQualifiedName"].startswith(SERVICE + ".")}
    edges = 0
    for name in models & gold.keys():
        lineage = om.get(f"lineage/table/name/{SERVICE}.{name}", upstreamDepth=1, downstreamDepth=0)
        edges += len(lineage.get("upstreamEdges", []))
    log = (output_dir / "demo_3_3_ingest_dbt.log").read_text()
    unresolved = sorted(set(re.findall(r"find the table '([^']+)'", log)))
    in_catalogue = {
        name: {
            "description": bool(t.get("description")),
            "columns_with_description": sum(1 for c in t.get("columns", []) if c.get("description")),
            "owners": sorted(o.get("name", "") for o in t.get("owners") or []),
            "test_cases": catalog_test_cases(om, t["fullyQualifiedName"]),
        }
        for name, t in sorted(gold.items())
    }

    result = {
        "dbt_core_version": manifest["metadata"]["dbt_version"],
        "manifest_schema": manifest["metadata"]["dbt_schema_version"].rsplit("/", 1)[-1],
        "exit_codes": runs,
        "gold_models_in_manifest": sorted(models),
        "gold_tables_in_catalogue": sorted(gold),
        "models_missing_from_catalogue": sorted(models - gold.keys()),
        "upstream_lineage_edges_into_gold": edges,
        "tags_in_catalogue": {n: sorted(tag["tagFQN"] for tag in t["tags"]) for n, t in sorted(gold.items()) if t.get("tags")},
        "dbt_warnings_unresolved_tables": unresolved,
        "dbt_workflow_errors_line": re.findall(r"Errors: (\d+)", log),
        "models_documented_in_manifest": sorted(documented),
        "owners_in_manifest": {name: n.get("config", {}).get("meta", {}).get("openmetadata", {}).get("owner")
                               for name, n in sorted(nodes.items())},
        "catalogue_documentation": in_catalogue,
    }
    (output_dir / "demo_3_3_ingestion_dbt.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")

    assert runs == {"postgres": 0, "dbt": 0}, runs
    assert not result["models_missing_from_catalogue"], result
    assert edges > 0, result
    wrong_owners = {n: in_catalogue[n]["owners"] for n in gold
                    if in_catalogue[n]["owners"] != ([OWNER_USER] if result["owners_in_manifest"].get(n) else [])}
    assert not wrong_owners, f"owner not resolved as expected: {wrong_owners}"
    wrong_tests = {n: sorted(in_catalogue[n]["test_cases"]) for n in gold
                   if sorted(in_catalogue[n]["test_cases"]) != sorted(dbt_tests.get(n, []))}
    assert not wrong_tests, f"catalogue test cases differ from the dbt tests: {wrong_tests}"
    assert sum(len(v) for v in dbt_tests.values()) == 13
    missing_descriptions = sorted(n for n in documented & gold.keys() if not in_catalogue[n]["description"])
    assert not missing_descriptions, f"described in dbt, not in the catalogue: {missing_descriptions}"
