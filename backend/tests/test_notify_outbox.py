import os
import sys

os.environ.setdefault("TABLE_NAME", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-southeast-2")
os.environ.setdefault("TOPIC_ARN", "arn:aws:sns:ap-southeast-2:123456789012:t")
os.environ.setdefault("API_URL", "https://api.example.com")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

import notify  # noqa: E402


class FakeTable:
    def __init__(self):
        self.puts = []

    def get_item(self, **kw):
        return {"Item": {"changed": []}}

    def update_item(self, **kw):
        pass

    def put_item(self, **kw):
        self.puts.append(kw["Item"])

    def query(self, **kw):
        return {"Items": [{"id": "v2", "backup": "Lens Pro"}]}


class FakeSns:
    def __init__(self):
        self.sent = []

    def publish(self, **kw):
        self.sent.append(kw)


def test_notify_saves_the_mail_with_vendor_link(monkeypatch):
    t, s = FakeTable(), FakeSns()
    monkeypatch.setattr(notify, "table", t)
    monkeypatch.setattr(notify, "sns", s)
    monkeypatch.setattr(notify, "_notifications", lambda run_id: [
        {"sk": "NOTIFY#r1#v1", "token": "tok123", "vendor": "v1", "vendor_name": "DJ Raj"}])
    monkeypatch.setattr(notify, "vendor_message", lambda *a: "Hello DJ")
    notify.notify_handler({"run_id": "r1"}, None)
    assert len(s.sent) == 1
    m = t.puts[0]
    assert m["sk"] == "MAIL#r1#v1" and m["to"] == "DJ Raj" and m["body"] == "Hello DJ"
    assert m["link"] == "https://api.example.com/v/tok123"
    assert m["run_id"] == "r1"


def test_escalation_mail_lists_only_pending_vendors(monkeypatch):
    t, s = FakeTable(), FakeSns()
    monkeypatch.setattr(notify, "table", t)
    monkeypatch.setattr(notify, "sns", s)
    monkeypatch.setattr(notify, "_notifications", lambda run_id: [
        {"sk": "NOTIFY#r1#v1", "vendor": "v1", "vendor_name": "DJ Raj", "status": "confirmed"},
        {"sk": "NOTIFY#r1#v2", "vendor": "v2", "vendor_name": "Photog", "status": "pending"}])
    r = notify.escalate_handler({"run_id": "r1"}, None)
    assert r["escalated"] == ["v2"]
    m = t.puts[0]
    assert m["sk"] == "MAIL#r1#escalation"
    assert "Photog" in m["body"] and "DJ Raj" not in m["body"]
    assert "backup: Lens Pro" in m["body"]
    assert "link" not in m
