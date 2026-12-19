import sys
sys.path.insert(0, "functions")

from sample_data import build_events
from scheduler import risks


def ev(id, start, dur, vendor, deps=(), fixed=False, dl=None):
    return {"id": id, "name": id.upper(), "start": start, "duration_min": dur,
            "vendor": vendor, "depends_on": list(deps),
            "fixed_start": fixed, "deadline_end": dl}


def kinds(res):
    return {(r["kind"], r["event"]) for r in res["risks"]}


def test_tight_handoff_is_flagged():
    r = risks([ev("a", "10:00", 60, "v1"), ev("b", "11:05", 30, "v1")])
    assert ("tight_handoff", "b") in kinds(r)
    assert [x for x in r["risks"] if x["kind"] == "tight_handoff"][0]["gap_min"] == 5


def test_zero_spare_time_is_high():
    r = risks([ev("d", "11:00", 60, "v3"), ev("c", "12:00", 60, "v2", deps=["d"], fixed=True)])
    assert ("no_spare_time", "d") in kinds(r)
    assert r["high"] >= 1


def test_little_spare_time_is_medium():
    r = risks([ev("e", "09:00", 60, "v4", dl="10:10")])
    hit = [x for x in r["risks"] if x["kind"] == "little_spare_time"]
    assert hit and hit[0]["slack_min"] == 10 and hit[0]["level"] == "medium"


def test_relaxed_plan_has_no_risks():
    r = risks([ev("x", "09:00", 30, "v5", dl="12:00")])
    assert r["risks"] == [] and r["high"] == 0


def test_demo_wedding_runs():
    r = risks(build_events())
    assert isinstance(r["risks"], list) and r["baseline_ok"]
