import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

from seating_solver import solve  # noqa: E402


def _g(i, group, **kw):
    d = {"id": i, "name": i.upper(), "group": group, "age": 30,
         "wheelchair": False, "needs_warm": False}
    d.update(kw)
    return d


def _tables(n, cap=4):
    return [{"id": f"t{k}", "name": f"Table {k}", "capacity": cap,
             "accessible": k == 1, "draft_free": k == 2} for k in range(1, n + 1)]


def test_default_solve_has_no_sticky_fields():
    r = solve([_g("a", "A"), _g("b", "A")], _tables(2), [])
    assert "moved" not in r


def test_sticky_keeps_existing_guests_in_place():
    old = [_g(f"o{i}", f"F{i // 3}") for i in range(9)]
    first = solve(old, _tables(4), [])
    new = [_g(f"n{i}", "Kapoor") for i in range(4)]
    r = solve(old + new, _tables(4), [], previous=first["assignment"])
    assert r["ok"]
    assert r["moved"] == []
    assert sorted(r["new_guests"]) == ["n0", "n1", "n2", "n3"]
    for gid, tid in first["assignment"].items():
        assert r["assignment"][gid] == tid


def test_sticky_moves_old_guest_only_when_a_hard_rule_needs_it():
    old = [_g(f"o{i}", "Old") for i in range(4)]
    previous = {g["id"]: "t1" for g in old}
    newcomer = _g("w", "Late", wheelchair=True)
    r = solve(old + [newcomer], _tables(2, cap=4), [], previous=previous)
    assert r["ok"]
    assert r["assignment"]["w"] == "t1"
    assert len(r["moved"]) == 1