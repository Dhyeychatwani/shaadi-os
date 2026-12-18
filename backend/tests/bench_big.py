import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

from seating_solver import solve  # noqa: E402


def make(n_guests=400, n_tables=52, seed=1):
    rng = random.Random(seed)
    guests, gi, k = [], 0, 0
    while gi < n_guests:
        k += 1
        size = min(rng.randint(2, 8), n_guests - gi)
        for _ in range(size):
            gi += 1
            guests.append({"id": f"g{gi}", "name": f"Guest {gi}", "group": f"G{k:02d}",
                           "side": "x", "age": 30, "wheelchair": False, "needs_warm": False})
    for g in rng.sample(guests, 6):
        g["wheelchair"] = True
    for g in rng.sample([x for x in guests if not x["wheelchair"]], 30):
        g["needs_warm"] = True
        g["age"] = 72
    tables = [{"id": f"t{i:02d}", "name": f"Table {i}", "capacity": 8,
               "accessible": i <= 4, "draft_free": 5 <= i <= 8} for i in range(1, n_tables + 1)]
    cons = [{"type": "must_not_sit_together", "a": "family:G03", "b": "family:G07", "reason": "feud"},
            {"type": "must_not_sit_together", "a": "guest:g10", "b": "guest:g200", "reason": "uncles"}]
    return guests, tables, cons


if __name__ == "__main__":
    guests, tables, cons = make()
    for it in (20000, 5000):
        t0 = time.time()
        r = solve(guests, tables, cons, iterations=it)
        dt = time.time() - t0
        print(f"iterations={it}: {dt:.1f}s ok={r['ok']} violations={len(r['violations'])} "
              f"notes={len(r['notes'])} cost={r['cost']}")
