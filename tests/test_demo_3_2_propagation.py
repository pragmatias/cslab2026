"""Demo 3.2 - Test 2: one business rule changes ("active customer", v1 -> v2). How many artefacts change in
scenario A (the rule copied in Superset, Metabase, Streamlit mode 1, rules.md) and in scenario B (the
Cube model)? After the switch, do the consumers of B equal the v2 reference value, and after how long?

The rule is evaluated at a fixed date (as_of, from the generator), never at now().
Output: output/demo_3_2_propagation.json (counts, values, delays, cache settings). The file state
the test starts from (v1) is restored at the end, whatever the outcome.
"""
import json
import shutil
import time
from pathlib import Path

import clients
import truth

A_DIR = Path("/lab/scenario_a")
MODEL = Path("/lab/cube/model/cubes/customers.yml")
V2_MODEL = Path("/lab/cube/versions/customers.v2.yml")
ARTEFACTS = ["superset_dataset.sql", "metabase_card.sql", "streamlit_mode1.sql", "rules.md"]
CUBE_SQL = "SELECT MEASURE(active_customers) AS active_customers FROM commerce_metrics"
TIMEOUT = 180
CACHE_WINDOW = 30  # seconds a cached BI reader is observed after the switch


def sql_of(version: str, name: str) -> str:
    """The SQL of an artefact: the file itself, or the fenced block of rules.md."""
    text = (A_DIR / version / name).read_text()
    if name == "rules.md":
        text = text.split("```sql\n")[1].split("```")[0]
    return text


def value(rows) -> int:
    row = rows[0]
    return int(row["active_customers"] if isinstance(row, dict) else row[0])


# region: scenario_a_apply
def apply_scenario_a(version: str, superset, metabase, ids: dict) -> dict:
    """Push the artefacts of `version` to the tools and read each one back: the value each yields."""
    ids["superset"] = superset.set_virtual_dataset(ids["superset_db"], "active_customers_rule",
                                                   sql_of(version, "superset_dataset.sql"))
    ids["metabase"] = metabase.set_card(ids["metabase_db"], "active_customers_rule",
                                        sql_of(version, "metabase_card.sql"))
    out = {"superset_dataset": value(superset.sql(ids["superset_db"], superset.dataset_sql(ids["superset"]))),
           "metabase_card": value(metabase.run_card(ids["metabase"]))}
    with clients.gold() as conn:
        out["streamlit_mode1"] = value(clients.query(conn, sql_of(version, "streamlit_mode1.sql")))
        out["rules_md"] = value(clients.query(conn, sql_of(version, "rules.md")))
    return out
# endregion: scenario_a_apply


def b_readers(superset, metabase):
    cube_db_s, cube_db_m = superset.database_id("cube-sql-api"), metabase.database_id("cube-sql-api")
    card = metabase.set_card(cube_db_m, "active_customers_cube", CUBE_SQL)
    return {
        "cube_sql_api": lambda: value(clients.query(clients.cube_sql(), CUBE_SQL)),
        "cube_rest": lambda: int(clients.cube_load(
            {"measures": ["commerce_metrics.active_customers"]})[0]["commerce_metrics.active_customers"]),
        "superset": lambda: value(superset.sql(cube_db_s, CUBE_SQL)),
        "metabase": lambda: value(metabase.sql(cube_db_m, CUBE_SQL)),
    }, {"metabase_saved_question_cached": lambda: value(metabase.run_card(card))}, card


def wait_for(read, expected: int, since: float, timeout: float = TIMEOUT) -> dict:
    """Poll `read` until it returns `expected`; record the seconds since `since` and the stale answers."""
    stale, last = [], None
    while time.time() - since < timeout:
        try:
            last = read()
        except Exception as exc:  # Cube answers an error while it recompiles
            last = f"error: {str(exc)[:80]}"
        if last == expected:
            return {"seconds": round(time.time() - since, 2), "stale_answers": stale, "value": last}
        stale.append(last)
        time.sleep(0.5)
    return {"seconds": None, "stale_answers": stale[-5:], "value": last}


def test_rule_change_propagation(output_dir):
    truth_v1, truth_v2 = truth.active_customers("v1"), truth.active_customers("v2")
    assert truth_v1 != truth_v2
    superset, metabase = clients.Superset(), clients.Metabase()
    ids = {"superset_db": superset.gold_database_id(), "metabase_db": metabase.gold_database_id()}
    readers, cached_readers, cached_card = b_readers(superset, metabase)
    v1_model = MODEL.read_text()
    record = {"truth": {"v1": truth_v1, "v2": truth_v2}, "as_of": str(truth.as_of())}
    try:
        # state v1
        a_v1 = apply_scenario_a("v1", superset, metabase, ids)
        b_v1 = {name: wait_for(read, truth_v1, time.time()) for name, read in readers.items()}
        record["v1"] = {"A": a_v1, "B": {k: v["value"] for k, v in b_v1.items()}}
        # cache on: Metabase adaptive TTL (cached answer lives multiplier x average run time); warm it up
        metabase.set_cache_policy({"type": "ttl", "multiplier": 1000, "min_duration_ms": 0})
        hits = []
        # the adaptive TTL needs the run history of the question: on a fresh instance the first hits come after about 25 runs
        for _ in range(120):
            rows, cached = metabase.run_card(cached_card, with_cache_flag=True)
            assert value(rows) == truth_v1
            hits.append(cached is not None)
            if hits[-3:] == [True, True, True]:
                break
            time.sleep(0.5)
        record["metabase_cache_hits_before_switch"] = hits

        # artefacts that change: counted by comparing the two states, not asserted by hand
        changed_a = [n for n in ARTEFACTS if (A_DIR / "v1" / n).read_text() != (A_DIR / "v2" / n).read_text()]
        changed_b = [MODEL.name] if V2_MODEL.read_text() != v1_model else []
        record["artefacts_changed"] = {"A": changed_a, "B": changed_b, "N_A": len(changed_a), "N_B": len(changed_b)}

        # switch to v2
        t0 = time.time()
        a_v2 = apply_scenario_a("v2", superset, metabase, ids)
        record["A_seconds_to_apply_and_read"] = round(time.time() - t0, 2)
        t1 = time.time()
        shutil.copyfile(V2_MODEL, MODEL)
        record["v2"] = {"A": a_v2, "B": {name: wait_for(read, truth_v2, t1) for name, read in readers.items()}}
        record["v2_with_cache"] = {name: wait_for(read, truth_v2, t1, CACHE_WINDOW) for name, read in cached_readers.items()}
        record["cache_settings"] = {"superset": "SQL Lab queries are not cached (no data cache configured)",
                                    "metabase": "adaptive TTL, multiplier 1000, min_duration_ms 0 on the root; "
                                                "ad hoc native queries are not cached, saved questions are"}
    finally:
        metabase.set_cache_policy({"type": "nocache"})
        MODEL.write_text(v1_model)
        (output_dir / "demo_3_2_propagation.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    assert record["artefacts_changed"]["N_A"] == 4 and record["artefacts_changed"]["N_B"] == 1
    assert all(v == truth_v1 for v in record["v1"]["A"].values()), record["v1"]
    assert all(v == truth_v2 for v in record["v2"]["A"].values()), record["v2"]["A"]
    assert all(v["seconds"] is not None for v in record["v2"]["B"].values()), record["v2"]["B"]
    # the cache observation only counts if the cache was really serving answers before the switch
    assert record["metabase_cache_hits_before_switch"][-1] is True
