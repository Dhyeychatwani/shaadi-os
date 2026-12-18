import sys
sys.path.insert(0, "functions")

from sample_data import build_events
from scheduler import plan
from ripple_flow import event_updates, vendor_message

EV = build_events()
CH = [{"event": "baraat", "delay_min": 90}, {"event": "dj_set", "deadline_end": "23:00"}]


def _opt(key):
    return next(o for o in plan(EV, CH)["options"] if o["key"] == key)


def test_event_updates_carry_shrink_and_deadline():
    ups = {u["id"]: u for u in event_updates(_opt("hold_deadlines"), CH)}
    assert ups["baraat"]["start"] == "19:30"
    assert ups["dj_set"]["duration_min"] == 120
    assert ups["dj_set"]["deadline_end"] == "23:00"
    assert ups["pheras"]["start"] == "21:30"


def test_vendor_message_lists_only_that_vendor():
    o = _opt("hold_deadlines")
    msg = vendor_message("Frames Studio", o["changed"], "photographer", "https://x/v/abc")
    assert "Baraat photography" in msg and "https://x/v/abc" in msg
    assert "DJ and dance floor" not in msg
