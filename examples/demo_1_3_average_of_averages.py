"""Demo 1.3 - A ratio stored per row of a daily gold table, then averaged by a dashboard.

aov_net and gross_margin_pct are right on each row of gold.daily_sales / gold.daily_category_margin.
A tool that averages those rows (AVG) returns an average of averages; the governed value is the
ratio of the sums over the whole scope (tests/truth.py). Illustration only (no claim).
"""
import json
from decimal import Decimal
from pathlib import Path

import clients
import truth

# region: average_of_averages
AVG_OF_AVG = """
SELECT avg(aov_net) FROM gold.daily_sales WHERE net_orders > 0
"""
# endregion: average_of_averages
AVG_MARGIN = "SELECT avg(gross_margin_pct) FROM gold.daily_category_margin"


def run(output: Path) -> dict:
    with clients.gold() as conn:
        avg_aov = Decimal(clients.query(conn, AVG_OF_AVG)[0][0])
        avg_margin = Decimal(clients.query(conn, AVG_MARGIN)[0][0])
        rows = clients.query(conn, "SELECT count(*) FROM gold.daily_sales")[0][0]
    aov, margin = truth.aov_net(), truth.gross_margin_pct()
    result = {
        "daily_sales_rows": rows,
        "aov_net": {"ratio_global": str(clients.cents(aov)), "average_of_rows": str(clients.cents(avg_aov)),
                    "gap_pct": str(((avg_aov - aov) / aov * 100).quantize(Decimal("0.01")))},
        "gross_margin_pct": {"ratio_global": str(margin.quantize(Decimal("0.0001"))),
                             "average_of_rows": str(avg_margin.quantize(Decimal("0.0001"))),
                             "gap_points": str(((avg_margin - margin) * 100).quantize(Decimal("0.01")))},
    }
    (output / "demo_1_3_average_of_averages.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path("/lab/output")), indent=2, ensure_ascii=False))
