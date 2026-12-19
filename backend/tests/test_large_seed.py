import os
import sys

os.environ.setdefault("TABLE_NAME", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-southeast-2")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

from large_seed import build_large  # noqa: E402
from seating_solver import solve  # noqa: E402


def _split(items):
    by = {}
    for it in items:
        by.setdefault(it["sk"].split("#")[0], []).append(it)
    return by


def test_large_wedding_shape():
    by = _split(build_large())
    ids = [g["id"] for g in by["GUEST"]]
    assert len(ids) == 400 and len(set(ids)) == 400
    assert len(by["TABLE"]) == 52
    assert "g10" in ids and "g40" in ids
    assert len(by["CONSTRAINT"]) >= 2
    assert len(by["EVENT"]) > 0 and len(by["VENDOR"]) > 0
    assert sum(1 for g in by["GUEST"] if g["wheelchair"]) == 6
    assert 15 <= sum(1 for g in by["GUEST"] if g["needs_warm"]) <= 40


def test_large_wedding_solves_with_no_hard_violations():
    by = _split(build_large())
    r = solve(by["GUEST"], by["TABLE"], by["CONSTRAINT"])
    assert r["ok"] and r["violations"] == []
    assert len(r["assignment"]) == 400
