"""Demo 1.1 - Metric drift in scenario A: the same two indicators, four hand-written queries on gold.

Each query is one an analyst could write in a consumer of scenario A (a Superset chart, a Metabase
question, the Streamlit app, an agent reading rules.md). Each forgets one rule of the governed
definition, and only one. They run on gold as role_global; the reference is tests/truth.py.
Illustration only (no claim): the gaps depend on this synthetic dataset.
"""
import json
from decimal import Decimal
from pathlib import Path

import clients
import truth

# region: naive_queries
NAIVE = {
    "refunds ignored": """
        SELECT sum(paid_amount) FILTER (WHERE NOT is_internal_test),
               count(*) FILTER (WHERE NOT is_cancelled AND NOT is_internal_test)
        FROM gold.fct_orders""",
    "test orders included": """
        SELECT sum(paid_amount - refunded_amount),
               count(*) FILTER (WHERE NOT is_cancelled)
        FROM gold.fct_orders""",
    "cancelled orders counted": """
        SELECT sum(paid_amount - refunded_amount) FILTER (WHERE NOT is_internal_test),
               count(*) FILTER (WHERE NOT is_internal_test)
        FROM gold.fct_orders""",
    "joined to order lines": """
        SELECT sum(o.paid_amount - o.refunded_amount) FILTER (WHERE NOT o.is_internal_test),
               count(DISTINCT o.order_id) FILTER (WHERE NOT o.is_cancelled AND NOT o.is_internal_test)
        FROM gold.fct_orders o JOIN gold.fct_order_items i USING (order_id)""",
}
# endregion: naive_queries


def run(output: Path) -> dict:
    ref_rev, ref_n = truth.net_revenue(), truth.net_order_count()
    result = {"reference": {"net_revenue": str(clients.cents(ref_rev)), "aov_net": str(clients.cents(ref_rev / ref_n))},
              "queries": {}}
    with clients.gold() as conn:
        for label, sql in NAIVE.items():
            revenue, n = clients.query(conn, sql)[0]
            revenue = Decimal(revenue)
            result["queries"][label] = {
                "net_revenue": str(clients.cents(revenue)),
                "net_revenue_gap_pct": str(((revenue - ref_rev) / ref_rev * 100).quantize(Decimal("0.01"))),
                "aov_net": str(clients.cents(revenue / n)),
                "aov_net_gap_pct": str(((revenue / n - ref_rev / ref_n) / (ref_rev / ref_n) * 100).quantize(Decimal("0.01"))),
            }
    (output / "demo_1_1_divergence.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path("/lab/output")), indent=2, ensure_ascii=False))
