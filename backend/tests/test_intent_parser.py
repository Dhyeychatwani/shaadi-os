import sys
sys.path.insert(0, "functions")

from sample_data import build_events
from intent_parser import keyword_parse, validate, parse
from scheduler import plan

EV = build_events()
DEMO = ("Baraat 30 minutes late hai. Photographer ko extra 15 minutes chahiye, "
        "but DJ has to finish by 11 PM.")


def test_demo_sentence():
    r = keyword_parse(DEMO, EV)
    assert {"event": "baraat", "delay_min": 30} in r["changes"]
    assert {"event": "photo_baraat", "extra_min": 15} in r["changes"]
    assert {"event": "dj_set", "deadline_end": "23:00"} in r["changes"]
    assert r["unmatched"] == []


def test_hinglish_early_and_hours():
    r = keyword_parse("dinner 30 minutes jaldi. DJ ko 1 hour extra", EV)
    assert {"event": "dinner", "delay_min": -30} in r["changes"]
    assert {"event": "dj_set", "extra_min": 60} in r["changes"]


def test_unmatched_is_reported():
    r = keyword_parse("something is late by 20 minutes", EV)
    assert r["changes"] == [] and r["unmatched"]


def test_validate_drops_bad_input():
    ids = {e["id"] for e in EV}
    out = validate([{"event": "nope", "delay_min": 5},
                    {"event": "baraat", "delay_min": "30"},
                    {"event": "baraat", "delay_min": 99999}], ids)
    assert out == [{"event": "baraat", "delay_min": 30}]


def test_end_to_end_with_scheduler():
    r = parse(DEMO, EV, use_bedrock=False)
    assert r["parser"] == "keyword"
    p = plan(EV, r["changes"])
    assert p["feasible"] and p["options"]
