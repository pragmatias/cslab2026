"""Demo 2.1 - Cubes and views in YAML on the dbt gold: each measure carries its own filter.

Members of the view commerce_metrics are asked by name through Cube's REST API (the global token):
the net revenue by country, then four measures of two grains. Each value is set next to
tests/truth.py, and the SQL Cube generates for each measure says which filter it applied: orders
measures exclude cancelled and internal test orders, payments measures exclude internal tests only.
Replayed by tests/test_demo_2_1_cube_model.py.
"""
import json
from decimal import Decimal
from pathlib import Path

import clients
import truth

CV = "commerce_metrics."
# region: by_country
BY_COUNTRY = {"measures": [CV + "net_revenue"], "dimensions": [CV + "country"]}
# endregion: by_country
# region: measures
MEASURES = {  # member -> (grain, reference value)
    "shipping_revenue": ("orders", truth.shipping_revenue),
    "net_order_count": ("orders", truth.net_order_count),
    "collected_amount": ("payments", truth.collected_amount),
    "net_revenue": ("payments", truth.net_revenue),
}
# endregion: measures


def count_text(value) -> str:
    """A count as an integer; a non-integral value is shown as is, never truncated."""
    d = Decimal(str(value))
    return str(int(d)) if d == d.to_integral_value() else str(d)


def run(output: Path) -> dict:
    rows = clients.cube_load(BY_COUNTRY)
    by_country = {r[CV + "country"]: str(clients.cents(r[CV + "net_revenue"])) for r in rows}
    truth_by_country = truth.net_revenue_by_country()
    result = {
        "by_country": {"query": BY_COUNTRY, "cube": dict(sorted(by_country.items())),
                       "truth": {k: str(clients.cents(truth_by_country[k])) for k in sorted(truth_by_country)}},
        "measures": {},
    }
    for name, (grain, want) in MEASURES.items():
        q = {"measures": [CV + name]}
        value = next(iter(clients.cube_load(q)[0].values()))
        expected = want()
        shown = count_text if isinstance(expected, int) else (lambda v: str(clients.cents(v)))
        sql = clients.cube_generated_sql(q).lower()
        result["measures"][name] = {
            "grain": grain, "cube": shown(value), "truth": shown(expected),
            "sql_filters": {flag: flag in sql for flag in ("is_cancelled", "is_internal_test")},
        }
    (output / "demo_2_1_cube_model.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path("/lab/output")), indent=2, ensure_ascii=False))
