"""Cube REST queries on the commerce_metrics view, built from a truth.Filter (same filter, two engines)."""
from truth import Filter

V = "commerce_metrics"


def cube_query(measures: list[str], f: Filter = Filter(), dimensions: list[str] = ()) -> dict:
    q = {"measures": [f"{V}.{m}" for m in measures], "dimensions": [f"{V}.{d}" for d in dimensions]}
    filters = [{"member": f"{V}.{member}", "operator": "equals", "values": [value]}
               for member, value in [("country", f.country), ("acquisition_channel", f.acquisition_channel),
                                     ("category", f.category)] if value]
    if filters:
        q["filters"] = filters
    if f.period:
        q["timeDimensions"] = [{"dimension": f"{V}.order_ts",
                                "dateRange": [f.period[0].isoformat(), f.period[1].isoformat()]}]
    return q
