"""pytest wiring: the output/ folder, and the lab root on sys.path (examples are replayed by tests)."""
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "tests"))      # clients.py, truth.py
sys.path.insert(0, str(LAB / "examples"))   # examples/demo_*.py, replayed by the test of their demo


@pytest.fixture(scope="session")
def output_dir() -> Path:
    path = Path(os.environ.get("CSLAB_OUTPUT_DIR", LAB / "output"))
    path.mkdir(parents=True, exist_ok=True)
    return path
