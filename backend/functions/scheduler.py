import heapq
from collections import defaultdict, deque


def to_min(t):
    h, m = (int(x) for x in t.split(":"))
    v = h * 60 + m
    return v + 1440 if v < 360 else v  # 00:30 means after midnight


def fmt(m):
    m %= 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def _norm(events):
    out = {}
    for e in events:
        out[e["id"]] = {
            "id": e["id"], "name": e["name"], "vendor": e.get("vendor"),
            "s": to_min(e["start"]), "d": int(e["duration_min"]),
            "deps": list(e.get("depends_on") or []),
            "anchor": e.get("anchor"),
            "fixed": bool(e.get("fixed_start")),
            "flex": int(e.get("min_flexible_shrink") or 0),
            "dl": to_min(e["deadline_end"]) if e.get("deadline_end") else None,
        }
    for e in out.values():
        e["deps"] = [p for p in e["deps"] if p in out]
        if e["anchor"] not in out:
            e["anchor"] = None
    return out


def _order(ev):
    need = {i: set(e["deps"]) | ({e["anchor"]} if e["anchor"] else set())
            for i, e in ev.items()}
    done, queued, out = set(), set(), []
    heap = []
    for i in ev:
        if not need[i]:
            heapq.heappush(heap, (ev[i]["s"], i))
            queued.add(i)
    while heap:
        _, i = heapq.heappop(heap)
        out.append(i)
        done.add(i)
        for j in ev:
            if j not in queued and need[j] <= done:
                heapq.heappush(heap, (ev[j]["s"], j))
                queued.add(j)
    if len(out) != len(ev):
        raise ValueError("circular dependency in events")
    return out


def _slack(ev, order, start, end, vendor_next):
    """Backward pass. For each event, the latest start that still respects every
    downstream rule: dependants, the same vendor's next job, hard deadlines and
    fixed (muhurat) starts. slack = latest start - planned start (None = nothing
    constrains it). slack <= 0 means the event is on the critical path."""
    dep_succ, anchor_succ = defaultdict(list), defaultdict(list)
    for j, e in ev.items():
        for p in e["deps"]:
            dep_succ[p].append(j)
        if e["anchor"]:
            anchor_succ[e["anchor"]].append(j)
    latest = {}
    for i in reversed(order):
        e = ev[i]
        ends = [latest[j] for j in dep_succ[i] if latest[j] is not None]
        nxt = vendor_next.get(i)
        if nxt is not None and latest[nxt] is not None:
            ends.append(latest[nxt])
        if e["dl"] is not None:
            ends.append(e["dl"])
        starts = [min(ends) - (end[i] - start[i])] if ends else []
        starts += [latest[j] for j in anchor_succ[i] if latest[j] is not None]
        if e["fixed"]:
            starts.append(e["s"])
        latest[i] = min(starts) if starts else None
    return {i: (None if latest[i] is None else latest[i] - start[i]) for i in order}


def run(events, changes=(), shrink=False, forced=None):
    """forced: {event_id: minutes} extra trimming applied on top of `shrink`,
    capped at each event's min_flexible_shrink."""
    forced = forced or {}
    ev = _norm(events)
    for c in changes:
        e = ev.get(c.get("event"))
        if e:
            e["s"] += int(c.get("delay_min") or 0)
            e["d"] += int(c.get("extra_min") or 0)
            if c.get("deadline_end"):
                e["dl"] = to_min(c["deadline_end"])
    start, end, free = {}, {}, {}
    rows, conflicts, items = [], [], []
    vendor_last, vendor_next = {}, {}
    order = _order(ev)
    for i in order:
        e = ev[i]
        s = e["s"]
        for p in e["deps"]:
            s = max(s, end[p])
        if e["anchor"]:
            s = max(s, start[e["anchor"]])
        if e["vendor"]:
            s = max(s, free.get(e["vendor"], 0))
        d, cut = e["d"], 0
        if shrink and e["dl"] is not None and e["flex"] > 0 and s + d > e["dl"]:
            cut = min(e["flex"], s + d - e["dl"])
            d -= cut
        extra = min(forced.get(i, 0), e["flex"] - cut)
        if extra > 0:
            d -= extra
            cut += extra
        if e["fixed"] and s > e["s"]:
            conflicts.append(f"{e['name']} is fixed at {fmt(e['s'])} but can only "
                             f"start at {fmt(s)} ({s - e['s']} min late)")
            items.append({"event": i, "name": e["name"], "kind": "fixed_start",
                          "late_by": s - e["s"]})
        if e["dl"] is not None and s + d > e["dl"]:
            conflicts.append(f"{e['name']} would end at {fmt(s + d)}, "
                             f"{s + d - e['dl']} min past its {fmt(e['dl'])} limit")
            items.append({"event": i, "name": e["name"], "kind": "deadline",
                          "late_by": s + d - e["dl"]})
        start[i], end[i] = s, s + d
        if e["vendor"]:
            if e["vendor"] in vendor_last:
                vendor_next[vendor_last[e["vendor"]]] = i
            vendor_last[e["vendor"]] = i
            free[e["vendor"]] = s + d
        rows.append({"id": i, "name": e["name"], "vendor": e["vendor"],
                     "start": fmt(s), "end": fmt(s + d),
                     "start_min": s, "end_min": s + d, "shrunk_by": cut})
    slack = _slack(ev, order, start, end, vendor_next)
    for r in rows:
        r["slack_min"] = slack[r["id"]]
        r["critical"] = slack[r["id"]] is not None and slack[r["id"]] <= 0
    return {"rows": rows, "conflicts": conflicts, "conflict_items": items}


def _ancestors_nearest_first(ev, target):
    """Everything `target` depends on (directly or through anchors), nearest first."""
    seen, out, q = {target}, [], deque([target])
    while q:
        cur = q.popleft()
        e = ev[cur]
        for p in list(e["deps"]) + ([e["anchor"]] if e["anchor"] else []):
            if p not in seen:
                seen.add(p)
                out.append(p)
                q.append(p)
    return out


def protect(events, changes=()):
    """Best effort to keep fixed (muhurat) starts: while a fixed event starts late,
    trim flexible events upstream of it, nearest first, then re-plan. Deadlines are
    protected the same way plan()'s 'hold deadlines' option does."""
    ev = _norm(events)
    forced = {}
    res = run(events, changes, True, forced)
    for _ in range(12):
        late = [c for c in res["conflict_items"] if c["kind"] == "fixed_start"]
        if not late:
            break
        need = late[0]["late_by"]
        before = need
        for a in _ancestors_nearest_first(ev, late[0]["event"]):
            room = ev[a]["flex"] - forced.get(a, 0)
            if room > 0 and need > 0:
                take = min(room, need)
                forced[a] = forced.get(a, 0) + take
                need -= take
        if need == before:
            break  # nothing upstream can give any more
        res = run(events, changes, True, forced)
    return res


def plan(events, changes):
    base = {r["id"]: r for r in run(events)["rows"]}
    variants = [
        ("hold_durations", "Keep every duration, accept the knock-on",
         lambda: run(events, changes, False)),
        ("hold_deadlines", "Hold the deadlines by trimming flexible events",
         lambda: run(events, changes, True)),
        ("protect_muhurat", "Protect the muhurat by trimming events before it",
         lambda: protect(events, changes)),
    ]
    options, seen = [], set()
    for key, label, fn in variants:
        res = fn()
        sig = tuple((r["id"], r["start_min"], r["end_min"]) for r in res["rows"])
        if sig in seen:
            continue
        seen.add(sig)
        changed = []
        for r in res["rows"]:
            b = base[r["id"]]
            if (r["start_min"], r["end_min"]) != (b["start_min"], b["end_min"]):
                changed.append({**r, "old_start": b["start"], "old_end": b["end"]})
        shrunk = [f"{r['name']} shortened by {r['shrunk_by']} min"
                  for r in res["rows"] if r["shrunk_by"]]
        trade = "; ".join(shrunk + res["conflicts"]) or "No rule broken"
        options.append({"key": key, "label": label, "trade_off": trade,
                        "schedule": res["rows"], "changed": changed,
                        "affected_vendors": sorted({r["vendor"] for r in changed if r["vendor"]}),
                        "conflicts": res["conflicts"]})
    if len(options) == 1:
        options[0]["label"] = "Ripple the changes through"
    return {"options": options,
            "feasible": any(not o["conflicts"] for o in options)}


def breaking_points(events, event_id, max_min=240):
    """Replay the day with `event_id` running 0..max_min minutes late and report the
    first minute each rule breaks. 'safe_without_trimming' keeps every duration;
    'safe_with_trimming' lets flexible events shrink (best case)."""
    ev = _norm(events)
    if event_id not in ev:
        raise ValueError(f"unknown event {event_id}")
    baseline = run(events)
    first_plain, first_best, firsts = None, None, {}
    for d in range(max_min + 1):
        ch = [{"event": event_id, "delay_min": d}]
        if first_plain is None and run(events, ch)["conflicts"]:
            first_plain = d
        best = protect(events, ch)
        if best["conflict_items"]:
            if first_best is None:
                first_best = d
            for c in best["conflict_items"]:
                firsts.setdefault((c["event"], c["kind"]),
                                  {"event": c["event"], "name": c["name"], "kind": c["kind"],
                                   "first_fails_at_min": d})
    return {
        "event": event_id, "name": ev[event_id]["name"], "max_min": max_min,
        "baseline_ok": not baseline["conflicts"],
        "safe_without_trimming": None if first_plain is None else max(first_plain - 1, 0),
        "safe_with_trimming": None if first_best is None else max(first_best - 1, 0),
        "breaks": sorted(firsts.values(), key=lambda b: b["first_fails_at_min"]),
        "slack": [{"id": r["id"], "name": r["name"], "slack_min": r["slack_min"],
                   "critical": r["critical"]} for r in baseline["rows"]],
    }


def risks(events, tight_min=15, vendor_names=None):
    """Tight spots in the current plan, found before anything goes wrong:
    events with little or no spare time (from the backward slack pass) and
    vendors with almost no gap between two jobs."""
    names = vendor_names or {}
    base = run(events)
    rows = base["rows"]
    found = []
    for r in rows:
        s = r["slack_min"]
        if s is None:
            continue
        if s <= 0:
            found.append({"level": "high", "kind": "no_spare_time", "event": r["id"],
                          "vendor": r["vendor"], "slack_min": s,
                          "message": f"{r['name']} has no spare time: any delay breaks a later rule"})
        elif s <= tight_min:
            found.append({"level": "medium", "kind": "little_spare_time", "event": r["id"],
                          "vendor": r["vendor"], "slack_min": s,
                          "message": f"{r['name']} can slip only {s} min before a later rule breaks"})
    by_vendor = defaultdict(list)
    for r in rows:
        if r["vendor"]:
            by_vendor[r["vendor"]].append(r)
    for v, lst in by_vendor.items():
        lst.sort(key=lambda r: r["start_min"])
        for a, b in zip(lst, lst[1:]):
            gap = b["start_min"] - a["end_min"]
            if gap < tight_min:
                found.append({"level": "medium", "kind": "tight_handoff", "event": b["id"],
                              "vendor": v, "gap_min": gap,
                              "message": f"{names.get(v, v)} has only {gap} min between "
                                         f"{a['name']} and {b['name']}"})
    rank = {"high": 0, "medium": 1}
    found.sort(key=lambda x: (rank[x["level"]], x["event"]))
    return {"risks": found,
            "high": sum(1 for x in found if x["level"] == "high"),
            "medium": sum(1 for x in found if x["level"] == "medium"),
            "baseline_ok": not base["conflicts"]}
