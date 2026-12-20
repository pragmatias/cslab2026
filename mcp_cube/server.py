"""MCP server over Cube's REST API (profile mcp-cube): the scenario B of the benchmark.

Two tools, no SQL tool by construction: an agent can read the model (cube_meta) and ask for
members of the view commerce_metrics (cube_load). Cube writes the SQL, applies the security
context and returns rows. The security context comes from the environment (CUBE_PROFILE), never
from the agent.
"""
import json
import os
import time

import jwt
import requests
from fastmcp import FastMCP

CUBE_API_URL = os.environ.get("CUBE_API_URL", "http://localhost:4000")
PROFILES = {"global": {"role": "global"}, "manager_fr": {"role": "manager_fr", "country": "FR"}}
VIEW = "commerce_metrics"

mcp = FastMCP("cube-commerce")


def _headers() -> dict:
    payload = PROFILES[os.environ.get("CUBE_PROFILE", "global")]
    return {"Authorization": jwt.encode(payload, os.environ["CUBEJS_API_SECRET"], algorithm="HS256")}


@mcp.tool
def cube_meta() -> str:
    """List the measures and dimensions of the view commerce_metrics, with their titles and descriptions."""
    r = requests.get(f"{CUBE_API_URL}/cubejs-api/v1/meta", headers=_headers(), timeout=60)
    r.raise_for_status()
    cubes = [c for c in r.json()["cubes"] if c["name"] == VIEW]
    members = [{"name": m["name"], "kind": kind, "title": m.get("title"), "description": m.get("description")}
               for c in cubes for kind in ("measures", "dimensions") for m in c[kind]]
    return json.dumps(members, ensure_ascii=False)


@mcp.tool
def cube_load(measures: list[str], dimensions: list[str] | None = None, filters: list[dict] | None = None,
              order: dict[str, str] | None = None, limit: int | None = None) -> str:
    """Query the view commerce_metrics. Members are written commerce_metrics.<name>.
    filters: [{"member": "commerce_metrics.country", "operator": "equals", "values": ["FR"]}]."""
    q = {"measures": measures}
    for key, value in (("dimensions", dimensions), ("filters", filters), ("order", order), ("limit", limit)):
        if value:
            q[key] = value
    for _ in range(120):
        r = requests.post(f"{CUBE_API_URL}/cubejs-api/v1/load", json={"query": q}, headers=_headers(), timeout=120)
        body = r.json()
        if body.get("error") == "Continue wait":
            time.sleep(0.5)
            continue
        if r.status_code >= 400:
            return json.dumps({"error": body.get("error", body)}, ensure_ascii=False)
        return json.dumps(body["data"], ensure_ascii=False)
    return json.dumps({"error": "Cube kept answering 'Continue wait'"})


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=int(os.environ.get("MCP_CUBE_PORT", "8081")))
