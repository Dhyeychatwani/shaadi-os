import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

import seating_solver as s  # noqa: E402
from bench_big import make  # noqa: E402
from sample_data import build_wedding  # noqa: E402


def demo():
    by = {}
    for it in build_wedding():
        by.setdefault(it["sk"].split("#")[0], []).append(it)
    return by["GUEST"], by["TABLE"], by.get("CONSTRAINT", [])


for name, data in (("demo71", demo()), ("big400", make())):
    for w in (12, 14, 16, 18):
        s.W_WARM = w
        t0 = time.time()
        r = s.solve(*data)
        print(f"{name} W_WARM={w:>2}: warm_notes={sum('needs a warm' in n for n in r['notes']):>2} "
              f"split_notes={sum('is split' in n for n in r['notes']):>2} "
              f"violations={len(r['violations'])} {time.time() - t0:.1f}s")
