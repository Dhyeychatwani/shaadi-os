import os
import sys

os.environ.setdefault("TABLE_NAME", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-southeast-2")
os.environ.setdefault("STATE_MACHINE_ARN",
                      "arn:aws:states:ap-southeast-2:123456789012:stateMachine:Test")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

import seating_flow as sf  # noqa: E402


def _g(i, group="A"):
    return {"id": i, "name": i.upper(), "group": group, "age": 30,
            "wheelchair": False, "needs_warm": False}


def _tables(n, cap=4):
    return [{"id": f"t{k}", "name": f"Table {k}", "capacity": cap,
             "accessible": k == 1, "draft_free": k == 2} for k in range(1, n + 1)]


def test_validate_flags_too_few_seats(monkeypatch):
    guests = [_g(f"g{i}") for i in range(9)]
    monkeypatch.setattr(sf, "_load", lambda: {"GUEST": guests, "TABLE": _tables(2)})
    r = sf.validate_handler({}, None)
    assert r["issue_count"] == 1
    assert "seats" in r["cause"]


def test_validate_ok_when_everything_fits(monkeypatch):
    guests = [_g(f"g{i}") for i in range(6)]
    monkeypatch.setattr(sf, "_load", lambda: {"GUEST": guests, "TABLE": _tables(2)})
    r = sf.validate_handler({}, None)
    assert r["issue_count"] == 0 and r["guest_count"] == 6


def test_solve_step_returns_plan(monkeypatch):
    guests = [_g(f"g{i}") for i in range(6)]
    monkeypatch.setattr(sf, "_load", lambda: {"GUEST": guests, "TABLE": _tables(2)})
    r = sf.solve_step_handler({}, None)
    assert r["ok"] and len(r["assignment"]) == 6


def test_explain_mentions_splits_and_warm_spots():
    ev = {"guest_count": 10, "violations": [], "cost": 5,
          "notes": ["Group A (3 guests) is split across t1, t2: x",
                    "Priya needs a warm spot but is at Table 1: y"]}
    r = sf.explain_handler(ev, None)
    assert "All 10 guests seated" in r["summary"]
    assert "1 group(s)" in r["summary"] and "1 elder(s)" in r["summary"]
