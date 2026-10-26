import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_data_profile_runs_on_fixtures():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "data_profile.py"), "--data", "tests/fixtures"],
                         capture_output=True, text=True, check=True, cwd=ROOT).stdout
    assert "## Listings (12)" in out and "constraint parser reproduce" in out
    assert "differs from recomputing with the CURRENT code: 0" in out
