"""Demo 1.3 - A non-additive ratio averaged over a daily gold table drifts from the global ratio;
Cube returns the global ratio under each filter (none, country, category, channel, period).

The average of the daily rows is what a dashboard does with AVG() on gold.daily_sales
(aov_net) and gold.daily_category_margin (gross_margin_pct). daily_sales has no category:
that cell is recorded as not applicable. Gaps are recorded per filter in output/demo_1_3_ratio_cube.json.
"""
import json
from datetime import date
from decimal import Decimal

import clients
import truth
from cube_queries import cube_query
from truth import Filter

FILTERS = {
    "none": Filter(),
    "country=FR": Filter(country="FR"),
    "category=electronics": Filter(category="electronics"),
    "acquisition_channel=paid_search": Filter(acquisition_channel="paid_search"),
    "period=2026-11": Filter(period=(date(2026, 11, 1), date(2026, 11, 30))),
}


def where(f: Filter, with_category: bool) -> tuple[str, list]:
    clauses, params = [], []
    for column, value in [("country", f.country), ("acquisition_channel", f.acquisition_channel)]:
        if value:
            clauses.append(f"{column} = %s")
            params.append(value)
    if f.category and with_category:
        clauses.append("category = %s")
        params.append(f.category)
    if f.period:
        clauses.append("order_date BETWEEN %s AND %s")
        params += list(f.period)
    return (" AND " + " AND ".join(clauses)) if clauses else "", params


def average_of_rows(conn, f: Filter) -> tuple[Decimal | None, Decimal]:
    aov = None
    if not f.category:
        sql, params = where(f, with_category=False)
        aov = Decimal(clients.query(conn, f"SELECT avg(aov_net) FROM gold.daily_sales WHERE net_orders > 0{sql}", params)[0][0])
    sql, params = where(f, with_category=True)
    margin = Decimal(clients.query(conn, f"SELECT avg(gross_margin_pct) FROM gold.daily_category_margin WHERE true{sql}", params)[0][0])
    return aov, margin


def test_cube_returns_global_ratio_and_average_of_rows_drifts(output_dir):
    record, cube_gaps, no_drift = {}, [], []
    with clients.gold() as conn:
        for label, f in FILTERS.items():
            aov, margin = truth.aov_net(f), truth.gross_margin_pct(f)
            row = clients.cube_load(cube_query(["aov_net", "gross_margin_pct"], f))[0]
            cube_aov, cube_margin = Decimal(str(row["commerce_metrics.aov_net"])), Decimal(str(row["commerce_metrics.gross_margin_pct"]))
            avg_aov, avg_margin = average_of_rows(conn, f)
            record[label] = {
                "aov_net": {"truth": str(clients.cents(aov)), "cube": str(clients.cents(cube_aov)),
                            "average_of_rows": str(clients.cents(avg_aov)) if avg_aov is not None else "non applicable",
                            "gap_pct": str(((avg_aov - aov) / aov * 100).quantize(Decimal("0.01"))) if avg_aov is not None else None},
                "gross_margin_pct": {"truth": str(margin.quantize(Decimal("0.0001"))), "cube": str(cube_margin.quantize(Decimal("0.0001"))),
                                     "average_of_rows": str(avg_margin.quantize(Decimal("0.0001"))),
                                     "gap_points": str(((avg_margin - margin) * 100).quantize(Decimal("0.01")))},
            }
            if clients.cents(cube_aov) != clients.cents(aov) or abs(cube_margin - margin) > Decimal("1e-9"):
                cube_gaps.append(label)
            if avg_margin.quantize(Decimal("0.0001")) == margin.quantize(Decimal("0.0001")):
                no_drift.append(label + " (marge)")
            if avg_aov is not None and clients.cents(avg_aov) == clients.cents(aov):
                no_drift.append(label + " (panier)")
    (output_dir / "demo_1_3_ratio_cube.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert not cube_gaps, f"Cube away from the global ratio under: {cube_gaps}"
    assert not no_drift, f"average of rows equal to the global ratio under: {no_drift}"
