"""Demo 1.4 - A multi_stage measure (grain: keep_only: []) computes each category's share of the total.

Without filter the shares sum to 1; with a filter on category the total is filtered too and the
share becomes 1.0, unless the measure excludes that filter from the total (filter: exclude).
Two shares: the categories' share of items_gross_revenue (line grain), and the countries' share
of net_revenue (payment grain, the measure of the whole series). Both are compared with
tests/truth.py. Replays examples/demo_1_4_share_of_total.py, which records them in
output/demo_1_4_share_of_total.json.
"""
from decimal import Decimal

import pytest

import clients
import demo_1_4_share_of_total
import truth

TOL = Decimal("1e-9")


@pytest.fixture(scope="module")
def result(output_dir) -> dict:
    return demo_1_4_share_of_total.run(output_dir)


def numbers(by_key: dict[str, dict]) -> dict[str, dict]:
    return {k: {m: Decimal(v) for m, v in d.items()} for k, d in by_key.items()}


def test_net_revenue_share_by_country_with_and_without_filter(result):
    by_country = truth.net_revenue_by_country()
    expected = {c: Decimal(v) for c, v in result["countries"]["truth"].items()}
    unfiltered = numbers(result["countries"]["unfiltered"])
    filtered = numbers(result["countries"]["filter_country_FR"])

    assert set(unfiltered) == set(expected) == set(by_country)
    assert abs(sum(d["net_revenue_share"] for d in unfiltered.values()) - 1) < TOL
    for c, d in unfiltered.items():
        assert clients.cents(d["net_revenue"]) == clients.cents(by_country[c])
        assert abs(d["net_revenue_share"] - expected[c]) < TOL
        assert abs(d["net_revenue_share_all_countries"] - expected[c]) < TOL
    assert list(filtered) == ["FR"]
    assert abs(filtered["FR"]["net_revenue_share"] - 1) < TOL
    assert abs(filtered["FR"]["net_revenue_share_all_countries"] - expected["FR"]) < TOL


def test_share_of_total_with_and_without_filter(result):
    expected = {c: Decimal(v) for c, v in result["categories"]["truth"].items()}
    unfiltered = numbers(result["categories"]["unfiltered"])
    filtered = numbers(result["categories"]["filter_category_electronics"])

    assert set(unfiltered) == set(expected) == set(truth.categories())
    assert abs(sum(d["revenue_share"] for d in unfiltered.values()) - 1) < TOL
    for c, d in unfiltered.items():
        assert abs(d["revenue_share"] - expected[c]) < TOL
        assert abs(d["revenue_share_all_categories"] - expected[c]) < TOL
    assert list(filtered) == ["electronics"]
    assert abs(filtered["electronics"]["revenue_share"] - 1) < TOL
    assert abs(filtered["electronics"]["revenue_share_all_categories"] - expected["electronics"]) < TOL
