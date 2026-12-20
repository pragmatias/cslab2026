"""Demo 3.3 - Can the semantic layer's metrics be registered in OpenMetadata, and linked to the tables they read?

A Metric entity is created through the REST API (POST /api/v1/metrics) and read back. The test records
the fields the entity carries, and whether the API accepts a lineage edge from a gold table to the metric.
Output: output/demo_3_3_metric_entity.json. The entity is deleted at the end (hard delete).
"""
import json

import requests

import clients

NAME = "cslab_active_customers_probe"


def test_metric_entity(output_dir):
    om = clients.OpenMetadata()
    om.delete(f"metrics/name/{NAME}", hardDelete="true")
    body = {"name": NAME, "description": "Probe: active customers (Cube measure customers.active_customers).",
            "metricExpression": {"language": "SQL", "code": "count_distinct(customer_id) over non-cancelled orders"},
            "metricType": "COUNT", "unitOfMeasurement": "COUNT"}
    created = om.post("metrics", body)
    result = {"create_status": created.status_code}
    try:
        assert created.status_code in (200, 201), created.text
        entity = om.get(f"metrics/name/{NAME}", fields="relatedMetrics,tags,owners")
        result["fields"] = sorted(entity)
        result["metric_expression"] = entity.get("metricExpression")
        table = om.get(f"tables/name/cslab_warehouse.warehouse.gold.fct_orders")
        edge = {"edge": {"fromEntity": {"id": table["id"], "type": "table"},
                         "toEntity": {"id": entity["id"], "type": "metric"}}}
        r = requests.put(f"{om.base}/lineage", headers=om.headers, json=edge, timeout=60)
        result["lineage_table_to_metric_status"] = r.status_code
        result["lineage_table_to_metric_body"] = r.text[:300]
        back = om.get(f"lineage/metric/name/{NAME}", upstreamDepth=1, downstreamDepth=0)
        result["upstream_nodes_read_back"] = sorted(n["fullyQualifiedName"] for n in back.get("nodes", []))
    finally:
        om.delete(f"metrics/name/{NAME}", hardDelete="true")
        (output_dir / "demo_3_3_metric_entity.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
