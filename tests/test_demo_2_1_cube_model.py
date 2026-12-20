"""Demo 2.1 - The cubes and the view written in YAML answer by member name, with the reference value.

Replays examples/demo_2_1_cube_model.py (the eight paths are checked by demo 1.6, the fan-out
by demo 2.2). The net revenue by country and four measures of two grains must equal tests/truth.py; the SQL
Cube generates must carry the filter of each measure's grain, and only it.
"""
import pytest

import demo_2_1_cube_model


@pytest.fixture(scope="module")
def result(output_dir) -> dict:
    return demo_2_1_cube_model.run(output_dir)


def test_members_by_name_give_the_ground_truth(result):
    assert result["by_country"]["cube"] == result["by_country"]["truth"]
    for name, m in result["measures"].items():
        assert m["cube"] == m["truth"], name


def test_each_measure_carries_its_own_filter(result):
    for name, m in result["measures"].items():
        assert m["sql_filters"]["is_internal_test"], name
        # Orders: cancelled orders excluded. Payments: a payment of a cancelled order was collected.
        assert m["sql_filters"]["is_cancelled"] == (m["grain"] == "orders"), name
