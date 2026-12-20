"""Demo 2.3 - A query covered by a `rollup` pre-aggregation is served by it; in rollup-only mode an uncovered query fails.

Three Cube instances on the same model are involved (profile semantic-preagg):
  cube-preagg       :4001  API + refresh worker, builds the rollups, falls back to PostgreSQL when a query is not covered
  cube-rollup-only  :4002  CUBEJS_ROLLUP_ONLY=true, never queries PostgreSQL
The covered query is net_revenue by country and by month. The uncovered one asks for acquisition_channel,
a dimension the rollup does not contain. Everything seen is recorded in output/demo_2_3_pre_aggregation.json.
"""
import json
from decimal import Decimal

import clients
import truth

V = "commerce_metrics."
PREAGG, ROLLUP_ONLY = "http://localhost:4001", "http://localhost:4002"

# region: covered_query
COVERED = {"measures": [V + "net_revenue"], "dimensions": [V + "country"],
           "timeDimensions": [{"dimension": V + "order_ts", "granularity": "month",
                               "dateRange": ["2020-01-01", "2030-12-31"]}]}
# endregion: covered_query
# region: uncovered_query
UNCOVERED = {"measures": [V + "net_revenue"], "dimensions": [V + "acquisition_channel"]}
# endregion: uncovered_query


def _run(q, url):
    """(status, answer): the REST answer with usedPreAggregations, or the error text."""
    try:
        body = clients.cube_load(q, base_url=url, full=True)
        return "ok", {"rows": len(body["data"]), "usedPreAggregations": sorted((body.get("usedPreAggregations") or {})), "data": body["data"]}
    except RuntimeError as e:
        return "error", {"message": str(e)[:300]}


def test_rollup_covers_and_rollup_only_mode(output_dir):
    out = {}
    for name, q in [("covered", COVERED), ("not_covered", UNCOVERED)]:
        for inst, url in [("preagg", PREAGG), ("rollup_only", ROLLUP_ONLY)]:
            status, ans = _run(q, url)
            out[f"{name}/{inst}"] = {"status": status, **{k: v for k, v in ans.items() if k != "data"}}
            out[f"{name}/{inst}"]["_data"] = ans.get("data")

    # The covered query: both instances answer from the rollup, with the true numbers.
    expected = {c: v for c, v in truth.net_revenue_by_country().items()}
    for inst in ("preagg", "rollup_only"):
        r = out[f"covered/{inst}"]
        assert r["status"] == "ok" and r["usedPreAggregations"], r
        by_country: dict[str, Decimal] = {}
        for row in r["_data"]:
            by_country[row[V + "country"]] = by_country.get(row[V + "country"], Decimal("0")) + Decimal(row[V + "net_revenue"])
        assert {c: clients.cents(v) for c, v in by_country.items()} == {c: clients.cents(v) for c, v in expected.items()}
        r["equals_truth_by_country"] = True

    # The uncovered query: the normal instance runs it on PostgreSQL (no pre-aggregation used), rollup-only refuses it.
    assert out["not_covered/preagg"]["status"] == "ok" and out["not_covered/preagg"]["usedPreAggregations"] == []
    assert out["not_covered/rollup_only"]["status"] == "error"

    for v in out.values():
        v.pop("_data", None)
    (output_dir / "demo_2_3_pre_aggregation.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
