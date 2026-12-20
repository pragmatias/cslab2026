"""C69, C70 - the Streamlit app reads with the identity of its profile, on all three paths.

2 profiles (global, manager_fr) x 3 paths (SQL on gold, Cube SQL API, Cube REST) x 3 country choices
((tous), FR, DE) = 18 cells, run headless with streamlit.testing. Each cell is compared with
tests/truth.py (the raw files), never with another query:
  - global: the chosen country, or every country;
  - manager_fr: FR whatever is chosen, except DE, which must come back empty ("-"): PostgreSQL RLS (C69)
    in mode 1, Cube's access_policy (C70) in modes 2 and 3, combined with the user's own filter.
The identity shown under the metrics must be the profile's (role, Cube SQL user, JWT payload).
Every cell is written to output/demo_3_1_streamlit_profiles.json; the assertions come after the record.
"""
import json

from streamlit.testing.v1 import AppTest

import clients
import truth
from truth import Filter

STREAMLIT_APP = "/lab/streamlit/app.py"
EMPTY = "-"
# What the caption must contain, per profile and path (the app's modes, in order).
IDENTITY = {
    "global": ["role_global", "cube_global", '"role": "global"'],
    "manager_fr": ["role_manager_fr", "cube_manager_fr", '"country": "FR"'],
}


def expected(profile: str, choice: str) -> tuple[str, str]:
    country = None if choice == "(tous)" else choice
    if profile == "manager_fr":
        if country not in (None, "FR"):
            return EMPTY, EMPTY
        country = "FR"
    f = Filter(country=country)
    return str(clients.cents(truth.net_revenue(f))), str(clients.cents(truth.aov_net(f)))


def shown(value: str) -> str:
    return value if value == EMPTY else str(clients.cents(value))


def _widget(widgets, label: str):
    return next(w for w in widgets if w.label == label)


def read_cells() -> list[dict]:
    app = AppTest.from_file(STREAMLIT_APP, default_timeout=300).run()
    profiles = _widget(app.sidebar.selectbox, "Profil").options
    modes = app.radio[0].options
    choices = _widget(app.selectbox, "Pays").options
    cells = []
    for profile in profiles:
        _widget(app.sidebar.selectbox, "Profil").set_value(profile).run()
        for i, mode in enumerate(modes):
            app.radio[0].set_value(mode).run()
            for choice in ["(tous)", "FR", "DE"]:
                assert choice in choices, choices
                _widget(app.selectbox, "Pays").set_value(choice).run()
                cell = {"profile": profile, "path": mode, "country": choice,
                        "expected": list(expected(profile, choice)), "expected_identity": IDENTITY[profile][i]}
                if app.exception:
                    cell["exception"] = [str(e.message)[:300] for e in app.exception]
                else:
                    cell["displayed"] = [shown(app.metric[0].value), shown(app.metric[1].value)]
                    cell["identity"] = app.caption[0].value
                cells.append(cell)
    return cells


def test_streamlit_profiles_read_with_their_identity(output_dir):
    cells = read_cells()
    (output_dir / "demo_3_1_streamlit_profiles.json").write_text(
        json.dumps({"cells": cells}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert len(cells) == 18  # 2 profiles x 3 paths x 3 country choices
    errors = [c for c in cells if "exception" in c]
    assert not errors, f"the app raised: {errors}"
    gaps = [c for c in cells if c["displayed"] != c["expected"]]
    assert not gaps, f"cells away from the truth: {gaps}"
    wrong_identity = [c for c in cells if c["expected_identity"] not in c["identity"]]
    assert not wrong_identity, f"identity not the profile's: {wrong_identity}"
