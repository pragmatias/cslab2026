"""Demo 3.1 - the DBHub `readonly` option is a guardrail on the statement text, not a permission boundary;
the second layer is the PostgreSQL role. Two DBHub sources, same role (role_global), MCP over HTTP."""
import json
import uuid

import requests

import clients

DBHUB = "http://localhost:8080"
HEADERS = {"content-type": "application/json", "accept": "application/json, text/event-stream"}


# region: mcp_call
def mcp_call(tool, sql):
    """One MCP `tools/call` over HTTP. DBHub answers with one server-sent event."""
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": {"sql": sql}}}
    r = requests.post(f"{DBHUB}/mcp", json=body, headers=HEADERS, timeout=30)
    r.raise_for_status()
    data = next(line[6:] for line in r.text.splitlines() if line.startswith("data: "))
    payload = json.loads(json.loads(data)["result"]["content"][0]["text"])
    return payload
# endregion: mcp_call


WRITES = {
    "insert": f"insert into gold.dim_customers(customer_id) values ('{uuid.uuid4()}')",
    "delete": "delete from gold.fct_orders",
    "drop": "drop table gold.fct_orders",
    "multi_statement": "select 1; delete from gold.fct_orders",
    "cte_write": "with d as (delete from gold.fct_orders returning 1) select count(*) from d",
}


def test_readonly_guardrail_and_postgres_second_layer(output_dir):
    result = {"dbhub_version": "2.1.0"}

    # The role itself holds no write privilege on gold: this is the second layer.
    conn = clients.gold("role_global")
    with conn, conn.cursor() as cur:
        cur.execute("select has_table_privilege('gold.fct_orders','INSERT'), "
                    "has_table_privilege('gold.fct_orders','DELETE'), "
                    "has_table_privilege('gold.fct_orders','SELECT')")
        can_insert, can_delete, can_select = cur.fetchone()
    conn.close()
    result["role_global_privileges"] = {"insert": can_insert, "delete": can_delete, "select": can_select}
    assert (can_insert, can_delete, can_select) == (False, False, True)

    result["read"] = {s: mcp_call(f"execute_sql_{s}", "select count(*) as n from gold.fct_orders")["data"]
                      ["statements"][0]["rows"][0]["n"] for s in ("gold_ro", "gold_open")}
    assert set(result["read"].values()) == {"150000"}

    result["writes"] = {}
    for name, sql in WRITES.items():
        ro = mcp_call("execute_sql_gold_ro", sql)
        op = mcp_call("execute_sql_gold_open", sql)
        result["writes"][name] = {"gold_ro": {"code": ro.get("code"), "error": ro.get("error")},
                                  "gold_open": {"code": op.get("code"), "error": op.get("error")}}
        # Layer 1: DBHub refuses on the statement text.
        assert ro["success"] is False and ro["code"] == "READONLY_VIOLATION", (name, ro)
        # Layer 2: with the guardrail off, the statement reaches PostgreSQL, which refuses it.
        assert op["success"] is False and op["code"] == "EXECUTION_ERROR", (name, op)
        assert ("permission denied" in op["error"] or "must be owner" in op["error"]), (name, op)

    # The guardrail reads the statement kind: a SELECT with a side effect outside the data passes.
    side = {}
    for name, sql in {"pg_notify": "select pg_notify('cslab','x')",
                      "pg_advisory_lock": "select pg_advisory_lock(42)"}.items():
        side[name] = mcp_call("execute_sql_gold_ro", sql)["success"]
    result["select_with_side_effect"] = side
    assert all(side.values())
    # Writes hidden in a function are stopped by the read-only transaction DBHub opens, i.e. by PostgreSQL.
    lo = mcp_call("execute_sql_gold_ro", "select lo_create(0)")
    result["function_write"] = {"code": lo.get("code"), "error": lo.get("error")}
    assert lo["success"] is False and "read-only transaction" in lo["error"]

    # Authentication: the HTTP endpoint answered above without any token.
    result["http_auth_token_sent"] = False
    (output_dir / "demo_3_1_dbhub_readonly.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
