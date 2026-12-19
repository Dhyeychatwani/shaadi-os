import sys
sys.path.insert(0, "functions")
from sample_data import build_vendors


def test_every_vendor_has_a_backup():
    v = build_vendors()
    assert len(v) == 7 and all(x["backup"] and x["backup"] != x["name"] for x in v)
