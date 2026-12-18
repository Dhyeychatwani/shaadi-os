import sys
sys.path.insert(0, "functions")

from collections import Counter
from sample_data import build_guests, build_tables, build_constraints
from seating_solver import solve


def test_sample_wedding_is_valid():
    r = solve(build_guests(), build_tables(), build_constraints())
    assert r["ok"], r["violations"]
    a = r["assignment"]
    assert all(a[g["id"]] == "t01" for g in build_guests() if g["wheelchair"])
    assert max(Counter(a.values()).values()) <= 8
    assert a["g10"] != a["g40"]


def test_overfull_is_reported():
    r = solve(build_guests(), build_tables()[:5], build_constraints())
    assert not r["ok"] and any("seats" in i for i in r["issues"])


def test_no_accessible_table_is_reported():
    tables = [dict(t, accessible=False) for t in build_tables()]
    r = solve(build_guests(), tables, build_constraints())
    assert not r["ok"] and r["issues"]
