import random
from collections import Counter, defaultdict

HARD = 1000      # broken rule
W_SPLIT = 10     # group split across tables
W_WARM = 12       # elder not at draft-free table
W_MOVE = 40      # moving an already seated guest (only used with `previous`)


def _members(ref, guests):
    kind, _, val = ref.partition(":")
    if kind == "guest":
        return [g["id"] for g in guests if g["id"] == val]
    if kind == "family":
        return [g["id"] for g in guests if g["group"] == val]
    return []


def conflict_pairs(guests, constraints):
    pairs = {}
    for c in constraints:
        if c.get("type") != "must_not_sit_together":
            continue
        for a in _members(c["a"], guests):
            for b in _members(c["b"], guests):
                if a != b:
                    pairs[(min(a, b), max(a, b))] = c.get("reason", "conflict")
    return pairs


def diagnose(guests, tables):
    """Impossible cases, explained before we even try."""
    issues = []
    seats = sum(int(t["capacity"]) for t in tables)
    if len(guests) > seats:
        issues.append(f"{len(guests)} guests but only {seats} seats in total. "
                      f"Add {len(guests) - seats} seats or remove guests.")
    acc = sum(int(t["capacity"]) for t in tables if t.get("accessible"))
    wc = sum(1 for g in guests if g.get("wheelchair"))
    if wc > acc:
        issues.append(f"{wc} wheelchair guests but only {acc} seats at accessible tables.")
    return issues


def _cost(assign, gby, tby, pairs, groups, prev=None):
    cost = 0
    load = Counter(assign.values())
    for gid, tid in assign.items():
        g, t = gby[gid], tby[tid]
        if g.get("wheelchair") and not t.get("accessible"):
            cost += HARD
        if g.get("needs_warm") and not t.get("draft_free"):
            cost += W_WARM
    for tid, n in load.items():
        cap = int(tby[tid]["capacity"])
        if n > cap:
            cost += HARD * (n - cap)
    for a, b in pairs:
        if assign[a] == assign[b]:
            cost += HARD
    for ids in groups.values():
        cost += W_SPLIT * (len({assign[i] for i in ids}) - 1)
    if prev:
        cost += W_MOVE * sum(1 for gid, tid in prev.items() if assign[gid] != tid)
    return cost


def solve(guests, tables, constraints, iterations=20000, seed=7, previous=None):
    issues = diagnose(guests, tables)
    if issues:
        return {"ok": False, "issues": issues, "assignment": {}, "tables": {},
                "violations": [], "notes": []}

    gby = {g["id"]: g for g in guests}
    tby = {t["id"]: t for t in tables}
    prev = None
    if previous:
        prev = {g: t for g, t in previous.items() if g in gby and t in tby} or None
    pairs = conflict_pairs(guests, constraints)
    enemies = defaultdict(set)
    for a, b in pairs:
        enemies[a].add(b)
        enemies[b].add(a)
    groups = defaultdict(list)
    for g in guests:
        groups[g["group"]].append(g["id"])

    # greedy start: groups with wheelchair users first, then biggest groups
    remaining = {t["id"]: int(t["capacity"]) for t in tables}
    seated = defaultdict(set)
    group_tables = defaultdict(set)
    assign = {}
    if prev:
        for gid, tid in prev.items():
            assign[gid] = tid
            remaining[tid] -= 1
            seated[tid].add(gid)
            group_tables[gby[gid]["group"]].add(tid)
    order = sorted(groups.items(),
                   key=lambda kv: (not any(gby[i].get("wheelchair") for i in kv[1]), -len(kv[1])))
    for grp, ids in order:
        for gid in sorted(ids, key=lambda i: not gby[i].get("wheelchair")):
            if gid in assign:
                continue
            g = gby[gid]
            best, best_key = None, None
            for t in tables:
                tid = t["id"]
                if remaining[tid] <= 0:
                    continue
                c = 0
                if g.get("wheelchair") and not t.get("accessible"):
                    c += HARD
                if g.get("needs_warm") and not t.get("draft_free"):
                    c += W_WARM
                if seated[tid] & enemies[gid]:
                    c += HARD
                if group_tables[grp] and tid not in group_tables[grp]:
                    c += W_SPLIT
                key = (c, -remaining[tid])
                if best_key is None or key < best_key:
                    best, best_key = tid, key
            assign[gid] = best
            remaining[best] -= 1
            seated[best].add(gid)
            group_tables[grp].add(best)

    # local search: moves and swaps, accept if not worse
    rng = random.Random(seed)
    ids, tids = list(assign), list(tby)
    cap = {t: int(tby[t]["capacity"]) for t in tids}
    load = Counter(assign.values())
    cur = _cost(assign, gby, tby, pairs, groups, prev)
    for _ in range(iterations):
        a = rng.choice(ids)
        ta = assign[a]
        if rng.random() < 0.35:
            tb = rng.choice(tids)
            if tb == ta or load[tb] >= cap[tb]:
                continue
            assign[a] = tb
            new = _cost(assign, gby, tby, pairs, groups, prev)
            if new <= cur:
                cur = new
                load[ta] -= 1
                load[tb] += 1
            else:
                assign[a] = ta
        else:
            b = rng.choice(ids)
            tb = assign[b]
            if tb == ta:
                continue
            assign[a], assign[b] = tb, ta
            new = _cost(assign, gby, tby, pairs, groups, prev)
            if new <= cur:
                cur = new
            else:
                assign[a], assign[b] = ta, tb

    result = _report(assign, gby, tby, pairs, groups, cur)
    if prev:
        moved = [{"id": gid, "name": gby[gid]["name"], "from": tid, "to": assign[gid]}
                 for gid, tid in prev.items() if assign[gid] != tid]
        result["moved"] = moved
        result["new_guests"] = [gid for gid in assign if gid not in prev]
        result["cost"] = cur - W_MOVE * len(moved)
    return result


def _report(assign, gby, tby, pairs, groups, cost):
    violations, notes = [], []
    by_table = defaultdict(list)
    for gid, tid in assign.items():
        by_table[tid].append(gid)
    for tid, gids in by_table.items():
        if len(gids) > int(tby[tid]["capacity"]):
            violations.append(f"{tby[tid]['name']} is over capacity")
    for gid, g in gby.items():
        if g.get("wheelchair") and not tby[assign[gid]].get("accessible"):
            violations.append(f"{g['name']} uses a wheelchair but is not at an accessible table")
    for (a, b), reason in pairs.items():
        if assign[a] == assign[b]:
            violations.append(f"{gby[a]['name']} and {gby[b]['name']} share a table ({reason})")
    for grp, ids in groups.items():
        used = sorted({assign[i] for i in ids})
        if len(used) > 1:
            notes.append(f"Group {grp} ({len(ids)} guests) is split across {', '.join(used)}: "
                         f"no single table had room once other rules were met.")
    for gid, g in gby.items():
        if g.get("needs_warm") and not tby[assign[gid]].get("draft_free"):
            if g.get("wheelchair"):
                why = "wheelchair access takes priority over a draft-free spot"
            else:
                why = "the draft-free table is full"
            notes.append(f"{g['name']} needs a warm spot but is at {tby[assign[gid]]['name']}: {why}.")
    return {"ok": not violations, "issues": [], "cost": cost, "assignment": assign,
            "tables": dict(by_table), "violations": violations, "notes": notes}

def validate_assignment(assignment, guests, tables, constraints):
    """Check a hand-edited arrangement without changing it."""
    gby = {g["id"]: g for g in guests}
    tby = {t["id"]: t for t in tables}
    violations, assign = [], {}
    for gid, tid in (assignment or {}).items():
        if gid not in gby:
            continue
        if tid in tby:
            assign[gid] = tid
        else:
            violations.append(f"{gby[gid]['name']} is assigned to an unknown table")
    for gid, g in gby.items():
        if gid not in assign and gid not in (assignment or {}):
            violations.append(f"{g['name']} is not seated")
    sub = {gid: gby[gid] for gid in assign}
    pairs = {k: v for k, v in conflict_pairs(guests, constraints).items()
             if k[0] in assign and k[1] in assign}
    groups = defaultdict(list)
    for gid, g in sub.items():
        groups[g["group"]].append(gid)
    cost = _cost(assign, sub, tby, pairs, groups)
    rep = _report(assign, sub, tby, pairs, groups, cost)
    rep["violations"] = violations + rep["violations"]
    rep["ok"] = not rep["violations"]
    return rep
