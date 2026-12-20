"""Demo 4.2 - The MCP server exposes two tools, no SQL, relays the model's descriptions, holds the security context.

Replays examples/demo_4_2_mcp_server.py (the ten governed answers are checked by
demo 4.3). Asserted: the tools are cube_meta and cube_load, and no tool or argument carries SQL or an
identity; cube_meta lists the members of the view with the descriptions of the Cube model, unchanged;
the measures without a description are exactly the four shares of the total added in part 01 (demo 1.4),
as the bench sessions of demo 4.4 saw them; cube_load answers under the server's profile (global), with the
reference value.
"""
import pytest

import demo_4_2_mcp_server

LOAD_ARGUMENTS = ["dimensions", "filters", "limit", "measures", "order"]
# The shares of the total (demo 1.4) carry no description in the model; the bench (demo 4.4) ran on this model.
UNDESCRIBED = [f"commerce_metrics.{m}" for m in
               ("net_revenue_share", "net_revenue_share_all_countries", "revenue_share", "revenue_share_all_categories")]


@pytest.fixture(scope="module")
def result(output_dir) -> dict:
    return demo_4_2_mcp_server.run(output_dir)


def test_two_tools_no_sql_no_identity(result):
    assert sorted(result["tools"]) == ["cube_load", "cube_meta"]
    assert result["tools"]["cube_meta"] == []
    assert result["tools"]["cube_load"] == LOAD_ARGUMENTS     # no sql, token, role or profile argument


def test_cube_meta_relays_the_model(result):
    meta = result["cube_meta"]
    assert meta["same_members_as_cube"] and meta["same_descriptions_as_cube"], meta
    assert meta["measures"] and meta["measures_without_description"] == UNDESCRIBED, meta


def test_cube_load_under_the_server_profile(result):
    r = result["cube_load_net_revenue"]
    assert r["answer"] == r["truth_global"]
