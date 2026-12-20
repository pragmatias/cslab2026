"""Demo 1.4 - The share of the total, with and without a filter on the dimension it splits.

Cube computes a share with a multi_stage measure whose grain keeps no dimension (keep_only: []): the
total is computed once over the query's scope. A filter on the split dimension filters that total
too, and the share becomes 1.0, unless the measure excludes the filter from the total
(filter: exclude). Two shares: the categories' share of items_gross_revenue (line grain) and the
countries' share of net_revenue (payment grain). Each is read without filter, then with a filter on
its dimension, and set next to tests/truth.py. Replayed by tests/test_demo_1_4_share_of_total.py (C73).
"""
import json
from decimal import Decimal
from pathlib import Path

import clients
import truth
from cube_queries import cube_query
from truth import Filter

# region: share_queries
CATEGORY_MEASURES = ["items_gross_revenue", "revenue_share", "revenue_share_all_categories"]
COUNTRY_MEASURES = ["net_revenue", "net_revenue_share", "net_revenue_share_all_countries"]


def shares(measures: list[str], dimension: str, f: Filter = Filter()) -> dict[str, dict]:
    """One Cube REST query on commerce_metrics: the measures, split by the dimension, under the filter."""
    rows = clients.cube_load(cube_query(measures, f, dimensions=[dimension]))
    return {r[f"commerce_metrics.{dimension}"]: {m: Decimal(str(r[f"commerce_metrics.{m}"])) for m in measures}
            for r in rows}
# endregion: share_queries


def as_text(by_key: dict[str, dict]) -> dict:
    return {k: {m: str(v) for m, v in d.items()} for k, d in sorted(by_key.items())}


def run(output: Path) -> dict:
    total = truth.items_gross_revenue()
    by_country = truth.net_revenue_by_country()
    net_total = sum(by_country.values())
    result = {
        "categories": {
            "truth": {c: str(truth.items_gross_revenue(Filter(category=c)) / total) for c in sorted(truth.categories())},
            "unfiltered": as_text(shares(CATEGORY_MEASURES, "category")),
            "filter_category_electronics": as_text(shares(CATEGORY_MEASURES, "category", Filter(category="electronics"))),
        },
        "countries": {
            "truth": {c: str(v / net_total) for c, v in sorted(by_country.items())},
            "unfiltered": as_text(shares(COUNTRY_MEASURES, "country")),
            "filter_country_FR": as_text(shares(COUNTRY_MEASURES, "country", Filter(country="FR"))),
        },
    }
    (output / "demo_1_4_share_of_total.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path("/lab/output")), indent=2, ensure_ascii=False))
