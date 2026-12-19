import sys
sys.path.insert(0, "functions")

from seating_solver import validate_assignment

G = [{"id": "a", "name": "Asha", "group": "F1", "wheelchair": True},
     {"id": "b", "name": "Bhanu", "group": "F2"},
     {"id": "c", "name": "Chitra", "group": "F2"}]
T = [{"id": "t1", "name": "Table 1", "capacity": 2, "accessible": True},
     {"id": "t2", "name": "Table 2", "capacity": 2}]
C = [{"type": "must_not_sit_together", "a": "guest:b", "b": "guest:c", "reason": "feud"}]


def test_valid_arrangement():
    r = validate_assignment({"a": "t1", "b": "t2", "c": "t1"}, G, T, C)
    assert r["ok"], r["violations"]


def test_wheelchair_at_wrong_table():
    r = validate_assignment({"a": "t2", "b": "t1", "c": "t1"}, G, T, C)
    assert not r["ok"] and any("wheelchair" in v for v in r["violations"])


def test_conflicting_pair_and_capacity():
    r = validate_assignment({"a": "t1", "b": "t1", "c": "t1"}, G, T, C)
    assert any("share a table" in v for v in r["violations"])
    assert any("over capacity" in v for v in r["violations"])


def test_unseated_and_unknown_table():
    r = validate_assignment({"a": "t1", "b": "nope"}, G, T, C)
    assert any("unknown table" in v for v in r["violations"])
    assert any("Chitra is not seated" in v for v in r["violations"])
