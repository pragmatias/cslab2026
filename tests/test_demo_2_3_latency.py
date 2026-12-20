"""Demo 2.3 - Indicative cost of one query: net_revenue by country and month, same scope, three paths.

  gold SQL     the equivalent SQL run alone on the PostgreSQL gold (the floor, no Cube)
  Cube         the `cube` service (:4000), no pre-aggregation: Cube generates the SQL and PostgreSQL runs it
  Cube + rollup  cube-rollup-only (:4002): the answer comes from Cube Store

Each timed request has its own month-aligned range, so no path answers from a result it cached for a previous
iteration. A warm-up request per path is not counted. The numbers are indicative: this machine, this
volume, these iterations. The test asserts that the three paths agree on the figures and that
the rollup path is served by the pre-aggregation; it never asserts a speed.
Recorded in output/demo_2_3_latency.json.
"""
import json
import os
import platform
import statistics
import time
from datetime import date

import clients

V = "commerce_metrics."
ITERATIONS = 20


# region: sql_floor
SQL = """
SELECT o.country, date_trunc('month', o.order_ts) AS month, sum(p.paid_amount - p.refunded_amount)
FROM gold.fct_orders o JOIN gold.fct_payments p ON p.order_id = o.order_id
WHERE NOT p.is_internal_test AND o.order_ts >= %s AND o.order_ts < %s
GROUP BY 1, 2
"""
# endregion: sql_floor


def _cube_query(lo: date, hi_exclusive: date) -> dict:
    last = date.fromordinal(hi_exclusive.toordinal() - 1).isoformat()
    return {"measures": [V + "net_revenue"], "dimensions": [V + "country"],
            "timeDimensions": [{"dimension": V + "order_ts", "granularity": "month", "dateRange": [lo.isoformat(), last]}]}


def _stats(ms: list[float]) -> dict:
    s = sorted(ms)
    return {"median_ms": round(statistics.median(s), 1), "min_ms": round(s[0], 1),
            "p95_ms": round(s[int(0.95 * (len(s) - 1))], 1), "max_ms": round(s[-1], 1)}


def test_indicative_latency(output_dir):
    conn = clients.gold("role_global")
    first, last = clients.query(conn, "SELECT min(order_ts)::date, max(order_ts)::date FROM gold.fct_orders")[0]
    n_orders, n_payments = (clients.query(conn, f"SELECT count(*) FROM gold.{t}")[0][0] for t in ("fct_orders", "fct_payments"))
    months = (last.year - first.year) * 12 + last.month - first.month + 1
    start = date(first.year, first.month, 1)

    def add(d: date, k: int) -> date:
        t = d.year * 12 + d.month - 1 + k
        return date(t // 12, t % 12 + 1, 1)

    # distinct month-aligned ranges, starting from the full period and shrinking it from both ends
    ranges = [(add(start, a), add(start, months - b)) for a in range(months) for b in range(months) if a + b < months][:ITERATIONS + 1]
    assert len(ranges) >= ITERATIONS + 1, f"{len(ranges)} ranges only"
    warm, timed = ranges[0], ranges[1:]

    def run_sql(r):
        t = time.perf_counter()
        rows = clients.query(conn, SQL, r)
        return (time.perf_counter() - t) * 1000, {(c, m.date().isoformat()): clients.cents(v) for c, m, v in rows}

    def run_cube(url):
        def go(r):
            t = time.perf_counter()
            body = clients.cube_load(_cube_query(*r), base_url=url, full=True)
            ms = (time.perf_counter() - t) * 1000
            cells = {(row[V + "country"], row[V + "order_ts.month"][:10]): clients.cents(row[V + "net_revenue"]) for row in body["data"]}
            return ms, cells, sorted(body.get("usedPreAggregations") or {})
        return go

    paths = {"sql_gold": run_sql, "cube_without_preagg": run_cube("http://localhost:4000"),
             "cube_with_rollup": run_cube("http://localhost:4002")}
    times, last_cells, used = {}, {}, {}
    for name, fn in paths.items():
        fn(warm)
        ms = []
        for r in timed:
            res = fn(r)
            ms.append(res[0])
            last_cells.setdefault(name, []).append(res[1])
            if len(res) > 2:
                used[name] = res[2]
        times[name] = ms

    # same figures on every path, range by range
    for i in range(len(timed)):
        ref = last_cells["sql_gold"][i]
        for name in ("cube_without_preagg", "cube_with_rollup"):
            assert last_cells[name][i] == ref, (name, timed[i])
    assert used["cube_with_rollup"], used
    assert used["cube_without_preagg"] == [], used

    out = {"query": "net_revenue by country and month over a variable month range",
           "volume": {"orders": n_orders, "payments": n_payments, "period": [first.isoformat(), last.isoformat()]},
           "iterations": len(timed), "warmup_excluded": 1,
           "machine": {"cpu": os.cpu_count(), "system": platform.platform()},
           "pre_aggregations_used": used,
           "results": {n: _stats(m) for n, m in times.items()}}
    (output_dir / "demo_2_3_latency.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
