import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

import pytest  # noqa: E402
import whatif  # noqa: E402
from sample_data import build_events  # noqa: E402
from scheduler import breaking_points, plan, protect, run  # noqa: E402


def _rows(res):
    return {r["id"]: r for r in res["rows"]}


# ---------- slack and critical path ----------

def test_baseline_slack_matches_hand_calculation():
    r = _rows(run(build_events()))
    assert r["pheras"]["slack_min"] == 0 and r["pheras"]["critical"]
    assert r["jaimala"]["slack_min"] == 90      # pheras 21:30 minus jaimala end 20:00
    assert r["dj_set"]["slack_min"] == 30       # 23:00 limit minus 22:30 end
    assert r["dinner"]["slack_min"] is None     # nothing constrains it
    assert r["cleanup"]["critical"]


def test_critical_path_is_the_muhurat_to_cleanup_chain():
    crit = {i for i, r in _rows(run(build_events())).items() if r["critical"]}
    assert crit == {"pheras", "vidaai", "cleanup"}


def test_slack_is_negative_when_a_rule_is_already_broken():
    r = _rows(run(build_events(), [{"event": "baraat", "delay_min": 120}]))
    assert r["pheras"]["slack_min"] < 0 and r["pheras"]["critical"]


# ---------- protect the muhurat ----------

def _chain():
    return [
        {"id": "a", "name": "Setup", "vendor": "x", "start": "10:00", "duration_min": 60,
         "depends_on": [], "min_flexible_shrink": 30},
        {"id": "b", "name": "Muhurat", "vendor": "y", "start": "11:00", "duration_min": 30,
         "depends_on": ["a"], "fixed_start": True},
    ]


def test_protect_trims_upstream_event_to_keep_the_fixed_start():
    ch = [{"event": "a", "delay_min": 20}]
    assert run(_chain(), ch)["conflicts"]                      # plain: muhurat is late
    res = protect(_chain(), ch)
    assert res["conflicts"] == []
    assert _rows(res)["a"]["shrunk_by"] == 20 and _rows(res)["b"]["start"] == "11:00"


def test_protect_gives_up_honestly_when_nothing_can_be_trimmed():
    ch = [{"event": "a", "delay_min": 50}]                     # needs 50, only 30 available
    res = protect(_chain(), ch)
    assert res["conflicts"] and any("Muhurat" in c for c in res["conflicts"])
    assert _rows(res)["a"]["shrunk_by"] == 30                  # used all it could


def test_plan_offers_protect_option_only_when_it_helps():
    p = plan(_chain(), [{"event": "a", "delay_min": 20}])
    keys = [o["key"] for o in p["options"]]
    assert "protect_muhurat" in keys and p["feasible"]
    # the sample wedding has no flexible event before the pheras: no extra option
    p2 = plan(build_events(), [{"event": "baraat", "delay_min": 90}])
    assert [o["key"] for o in p2["options"]] == ["hold_durations", "hold_deadlines"]


# ---------- sensitivity sweep ----------

def test_baraat_breaking_points_on_the_sample_wedding():
    b = breaking_points(build_events(), "baraat")
    assert b["baseline_ok"]
    assert b["safe_without_trimming"] == 60
    assert b["safe_with_trimming"] == 90
    first = {(x["event"], x["kind"]): x["first_fails_at_min"] for x in b["breaks"]}
    assert first[("pheras", "fixed_start")] == 91
    assert first[("dj_set", "deadline")] == 121


def test_sweep_agrees_with_the_scheduler_at_the_boundary():
    ev = build_events()
    assert run(ev, [{"event": "baraat", "delay_min": 60}])["conflicts"] == []
    assert run(ev, [{"event": "baraat", "delay_min": 61}])["conflicts"]
    assert protect(ev, [{"event": "baraat", "delay_min": 90}])["conflicts"] == []
    assert protect(ev, [{"event": "baraat", "delay_min": 91}])["conflicts"]


def test_sweep_unknown_event_raises():
    with pytest.raises(ValueError):
        breaking_points(build_events(), "nope")


def test_sweep_that_never_breaks_reports_none():
    b = breaking_points(build_events(), "decor", max_min=10)
    assert b["safe_without_trimming"] is None and b["breaks"] == []


# ---------- API handler (real moto table) ----------

def _post(**body):
    return {"body": json.dumps(body)}


def test_whatif_handler_returns_breaking_points_and_writes_nothing(env):
    tbl, _ = env
    before = tbl.scan()["Count"]
    r = whatif.whatif_handler(_post(event="baraat"), None)
    out = json.loads(r["body"])
    assert r["statusCode"] == 200 and out["safe_with_trimming"] == 90
    assert tbl.scan()["Count"] == before


def test_whatif_handler_validates_input(env):
    assert whatif.whatif_handler({"body": "x"}, None)["statusCode"] == 400
    assert whatif.whatif_handler(_post(event="nope"), None)["statusCode"] == 400
    assert whatif.whatif_handler(_post(event="baraat", max_min="abc"), None)["statusCode"] == 400
    huge = whatif.whatif_handler(_post(event="baraat", max_min=10**9), None)
    assert json.loads(huge["body"])["max_min"] == 480          # clamped
