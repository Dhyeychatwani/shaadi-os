import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

import approve  # noqa: E402
import rsvp  # noqa: E402
import vendor_confirm  # noqa: E402
from conftest import PK, items_by_prefix  # noqa: E402
from sample_data import build_wedding  # noqa: E402
from seating_solver import solve  # noqa: E402


def _post(**body):
    return {"body": json.dumps(body)}


def _seat_everyone(tbl):
    items = build_wedding()
    by = {}
    for it in items:
        by.setdefault(it["sk"].split("#")[0], []).append(it)
    r = solve(by["GUEST"], by["TABLE"], by["CONSTRAINT"])
    tbl.put_item(Item={"pk": PK, "sk": "ARRANGEMENT#current", "assignment": r["assignment"],
                       "violations": r["violations"], "notes": r["notes"], "cost": r["cost"]})
    return r


# ---------- late RSVP handler ----------

def test_rsvp_needs_an_existing_plan_first(env):
    r = rsvp.rsvp_handler(_post(family="Malhotra", size=5), None)
    assert r["statusCode"] == 409


def test_rsvp_seats_new_family_with_hard_rules_intact(env):
    tbl, _ = env
    _seat_everyone(tbl)
    r = rsvp.rsvp_handler(_post(family="Malhotra family", size=5, wheelchairs=1, elders=1), None)
    out = json.loads(r["body"])
    assert r["statusCode"] == 200 and out["ok"] is True
    assert out["added"] == 5 and out["family"] == "Malhotra"  # "family" suffix stripped
    assert len(items_by_prefix(tbl, "GUEST#late-")) == 5
    assert out["moved_count"] <= 3  # existing guests move only if a hard rule forces it
    # the wheelchair newcomer must sit at an accessible table
    wc = next(g for g in items_by_prefix(tbl, "GUEST#late-") if g["wheelchair"])
    accessible = {t["id"] for t in items_by_prefix(tbl, "TABLE#") if t["accessible"]}
    assert out["assignment"][wc["id"]] in accessible


def test_rsvp_rejects_bad_input(env):
    tbl, _ = env
    _seat_everyone(tbl)
    for body in ({"family": "", "size": 3}, {"family": "X", "size": 0},
                 {"family": "X", "size": 31}, {"family": "X", "size": 2, "wheelchairs": 2, "elders": 1}):
        assert rsvp.rsvp_handler(_post(**body), None)["statusCode"] == 400
    assert rsvp.rsvp_handler({"body": "not json"}, None)["statusCode"] == 400
    assert items_by_prefix(tbl, "GUEST#late-") == []  # nothing written


def test_rsvp_impossible_party_is_reported_not_crashed(env):
    tbl, _ = env
    _seat_everyone(tbl)
    # demo hall: 10 tables x 8 = 80 seats, 63 guests; 30 more cannot fit
    r = rsvp.rsvp_handler(_post(family="Big", size=30), None)
    assert r["statusCode"] == 409
    assert "seats" in json.loads(r["body"])["error"]


# ---------- vendor confirmation page ----------

def _approved_run(tbl):
    approve.approve_handler(
        _post(option_key="hold_durations", changes=[{"event": "baraat", "delay_min": 30}]), None)
    return items_by_prefix(tbl, "NOTIFY#")


def _call(token, method):
    return vendor_confirm.confirm_handler(
        {"pathParameters": {"token": token}, "requestContext": {"http": {"method": method}}}, None)


def test_unknown_token_is_404(env):
    assert _call("nope", "GET")["statusCode"] == 404


def test_vendor_can_view_then_confirm_and_run_completes(env):
    tbl, _ = env
    notes = _approved_run(tbl)
    assert len(notes) >= 2
    first = notes[0]
    page = _call(first["token"], "GET")
    assert page["statusCode"] == 200 and "Confirm" in page["body"]

    for n in notes:
        r = _call(n["token"], "POST")
        assert "Confirmed" in r["body"]
    assert all(n["status"] == "confirmed" for n in items_by_prefix(tbl, "NOTIFY#"))
    run = items_by_prefix(tbl, "RUN#")[0]
    assert run["status"] == "all_confirmed"
    assert "Already confirmed" in _call(first["token"], "GET")["body"]


def test_partial_confirmation_does_not_complete_the_run(env):
    tbl, _ = env
    notes = _approved_run(tbl)
    _call(notes[0]["token"], "POST")
    assert items_by_prefix(tbl, "RUN#")[0]["status"] != "all_confirmed"


def test_vendor_name_is_html_escaped_on_the_public_page(env):
    tbl, _ = env
    n = _approved_run(tbl)[0]
    tbl.update_item(Key={"pk": PK, "sk": n["sk"]}, UpdateExpression="SET vendor_name = :v",
                    ExpressionAttributeValues={":v": "<script>alert(1)</script>"})
    body = _call(n["token"], "GET")["body"]
    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;" in body
