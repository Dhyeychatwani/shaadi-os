import json
import os
import sys


sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

import approve  # noqa: E402
import ripple  # noqa: E402
import wedding  # noqa: E402
from conftest import PK, items_by_prefix  # noqa: E402
from ripple_flow import schedule_version  # noqa: E402

CHANGE = [{"event": "baraat", "delay_min": 30}]


def _events(tbl):
    return items_by_prefix(tbl, "EVENT#")


def _post(**body):
    return {"body": json.dumps(body)}


def test_ripple_returns_base_version(env):
    tbl, _ = env
    r = ripple.ripple_handler(_post(text="Baraat 30 minutes late hai"), None)
    out = json.loads(r["body"])
    assert out["base_version"] == schedule_version(_events(tbl))


def test_approve_once_succeeds_and_starts_one_workflow(env):
    tbl, sfn = env
    v = schedule_version(_events(tbl))
    r = approve.approve_handler(_post(option_key="hold_durations", changes=CHANGE,
                                      base_version=v), None)
    assert r["statusCode"] == 200
    assert len(sfn.started) == 1
    baraat = next(e for e in _events(tbl) if e["id"] == "baraat")
    assert baraat["start"] == "18:30"


def test_repeating_the_same_approval_does_not_shift_twice(env):
    tbl, sfn = env
    v = schedule_version(_events(tbl))
    body = dict(option_key="hold_durations", changes=CHANGE, base_version=v)
    assert approve.approve_handler(_post(**body), None)["statusCode"] == 200
    again = approve.approve_handler(_post(**body), None)
    assert again["statusCode"] == 409
    assert len(sfn.started) == 1
    baraat = next(e for e in _events(tbl) if e["id"] == "baraat")
    assert baraat["start"] == "18:30"  # shifted once, not twice


def test_stale_preview_is_rejected_and_changes_nothing(env):
    tbl, sfn = env
    before = sorted((e["id"], e["start"]) for e in _events(tbl))
    r = approve.approve_handler(_post(option_key="hold_durations", changes=CHANGE,
                                      base_version="stale0000000"), None)
    assert r["statusCode"] == 409
    assert "changed since" in json.loads(r["body"])["error"]
    assert sfn.started == []
    assert before == sorted((e["id"], e["start"]) for e in _events(tbl))


def test_lock_blocks_a_racing_duplicate_even_without_base_version(env):
    tbl, sfn = env
    # Simulate request A having already taken the lock for this schedule state.
    tbl.put_item(Item={"pk": PK, "sk": f"APPROVAL#{schedule_version(_events(tbl))}"})
    r = approve.approve_handler(_post(option_key="hold_durations", changes=CHANGE), None)
    assert r["statusCode"] == 409
    assert "already approved" in json.loads(r["body"])["error"]
    assert sfn.started == []


def test_old_clients_without_base_version_still_work(env):
    _, sfn = env
    r = approve.approve_handler(_post(option_key="hold_durations", changes=CHANGE), None)
    assert r["statusCode"] == 200
    assert len(sfn.started) == 1


def test_get_wedding_hides_internal_lock_items(env):
    tbl, _ = env
    approve.approve_handler(_post(option_key="hold_durations", changes=CHANGE), None)
    r = wedding.get_wedding_handler({}, None)
    assert r["statusCode"] == 200
    body = json.loads(r["body"])
    assert "approvals" not in body
    assert len(body["runs"]) == 1


def test_schedule_version_is_stable_and_sensitive():
    ev = [{"id": "a", "start": "10:00", "duration_min": 30},
          {"id": "b", "start": "11:00", "duration_min": 60, "deadline_end": "13:00"}]
    assert schedule_version(ev) == schedule_version(list(reversed(ev)))
    moved = [dict(ev[0], start="10:05"), ev[1]]
    assert schedule_version(moved) != schedule_version(ev)
