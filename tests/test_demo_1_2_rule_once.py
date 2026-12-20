"""Demo 1.2 - The rule is written once, in Cube's YAML, and every user of the view reads it.

Replays examples/demo_1_2_rule_once.py (the eight paths are checked by demo 1.6, the access
policy by demo 3.1). The same SQL API query, as cube_global then cube_manager_fr, must give the ground
truth of its scope (whole shop, France); the view must expose exactly the members its YAML includes.
"""
import re
from pathlib import Path

import pytest

import demo_1_2_rule_once

VIEW = Path("/lab/cube/model/views/commerce_metrics.yml")


@pytest.fixture(scope="module")
def result(output_dir) -> dict:
    return demo_1_2_rule_once.run(output_dir)


def test_one_query_two_users_ground_truth(result):
    assert set(result["users"]) == {"cube_global", "cube_manager_fr"}
    for user, r in result["users"].items():
        assert (r["net_revenue"], r["aov_net"]) == (r["truth"]["net_revenue"], r["truth"]["aov_net"]), user
    assert result["users"]["cube_manager_fr"]["net_revenue"] != result["users"]["cube_global"]["net_revenue"]


def test_view_exposes_only_its_includes(result):
    cubes_part = VIEW.read_text(encoding="utf-8").split("access_policy:")[0]
    included = sorted(m.strip() for line in re.findall(r"includes: \[(.*)\]", cubes_part) for m in line.split(","))
    assert result["view_members"] == included
