import sys
sys.path.insert(0, "functions")

from sample_data import build_events
from scheduler import run, plan, fmt, to_min


def test_baseline_is_clean():
    res = run(build_events())
    assert res["conflicts"] == []
    orig = {e["id"]: e["start"] for e in build_events()}
    for r in res["rows"]:
        assert r["start"] == orig[r["id"]], r["id"]


def test_small_delay_ripples_without_conflict():
    p = plan(build_events(), [{"event": "baraat", "delay_min": 30},
                              {"event": "photo_baraat", "extra_min": 15}])
    assert len(p["options"]) == 1 and p["feasible"]
    o = p["options"][0]
    rows = {r["id"]: r for r in o["schedule"]}
    assert rows["milni"]["start"] == "19:30"
    assert rows["pheras"]["start"] == "21:30"
    assert "photographer" in o["affected_vendors"]
    assert "pandit" not in o["affected_vendors"]


def test_big_delay_offers_two_options():
    p = plan(build_events(), [{"event": "baraat", "delay_min": 90}])
    assert len(p["options"]) == 2 and p["feasible"]
    hold_dur, hold_dl = p["options"]
    assert hold_dur["conflicts"] and not hold_dl["conflicts"]
    dj = {r["id"]: r for r in hold_dl["schedule"]}["dj_set"]
    assert dj["shrunk_by"] == 30 and dj["end"] == "23:00"


def test_impossible_is_reported():
    p = plan(build_events(), [{"event": "baraat", "delay_min": 120}])
    assert not p["feasible"]
    assert all(o["conflicts"] for o in p["options"])
    assert any("Pheras" in c for o in p["options"] for c in o["conflicts"])
