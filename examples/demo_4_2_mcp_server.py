"""Demo 4.2 - The MCP server of the lab, read through the MCP protocol: two tools, no SQL.

tools/list gives the tools and their arguments; cube_meta must relay the members of the view
commerce_metrics with the descriptions written in the Cube model (compared with Cube's own /meta);
one cube_load call gives the net revenue under the security context the server holds (CUBE_PROFILE,
"global" in compose.yaml), compared with tests/truth.py. Replayed by tests/test_demo_4_2_mcp_server.py.
"""
import json
from pathlib import Path

import requests

import clients
import truth

CV = "commerce_metrics."


def cube_descriptions() -> dict:
    """Member -> description, as Cube's REST API lists them for the global profile."""
    r = requests.get(f"{clients.CUBE_API_URL}/cubejs-api/v1/meta",
                     headers={"Authorization": clients.cube_token("global")}, timeout=60)
    r.raise_for_status()
    view = next(c for c in r.json()["cubes"] if c["name"] == "commerce_metrics")
    return {m["name"]: m.get("description") for kind in ("measures", "dimensions") for m in view.get(kind, [])}


def run(output: Path) -> dict:
    mcp = clients.McpSession()
    # region: mcp_calls
    tools = mcp.tools()
    members = mcp.call("cube_meta", {})
    rows = mcp.call("cube_load", {"measures": [CV + "net_revenue"]})
    # endregion: mcp_calls
    cube = cube_descriptions()
    result = {
        "tools": {t["name"]: sorted(t.get("inputSchema", {}).get("properties", {})) for t in tools},
        "cube_meta": {
            "members": len(members),
            "measures": sorted(m["name"].removeprefix(CV) for m in members if m["kind"] == "measures"),
            "measures_without_description": sorted(m["name"] for m in members if m["kind"] == "measures" and not m["description"]),
            "same_members_as_cube": sorted(m["name"] for m in members) == sorted(cube),
            "same_descriptions_as_cube": all(m["description"] == cube.get(m["name"]) for m in members),
        },
        "cube_load_net_revenue": {"answer": str(clients.cents(rows[0][CV + "net_revenue"])),
                                  "truth_global": str(clients.cents(truth.net_revenue()))},
    }
    (output / "demo_4_2_mcp_server.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path("/lab/output")), indent=2, ensure_ascii=False))
