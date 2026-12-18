import json
import os
import re
import uuid
from collections import Counter
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

from seating_solver import solve

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"


def _num(o):
    if isinstance(o, Decimal):
        return int(o) if o == int(o) else float(o)
    raise TypeError(str(type(o)))


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, default=_num)}


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def rsvp_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return _resp(400, {"error": "Request body must be JSON."})

    family = re.sub(r"\s+", " ", str(body.get("family", "")).strip())[:40]
    family = re.sub(r"\s+family$", "", family, flags=re.I)
    size = _int(body.get("size"))
    wheel = _int(body.get("wheelchairs"))
    elders = _int(body.get("elders"))
    if not family:
        return _resp(400, {"error": "Family name is required."})
    if not 1 <= size <= 30:
        return _resp(400, {"error": "Party size must be between 1 and 30."})
    if wheel < 0 or elders < 0 or wheel + elders > size:
        return _resp(400, {"error": "Wheelchair users plus elders cannot be more than the party size."})

    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    by = {}
    for it in items:
        by.setdefault(it["sk"].split("#")[0], []).append(it)
    current = by.get("ARRANGEMENT", [])
    if not current:
        return _resp(409, {"error": "Seat the guests first, then add late RSVPs."})
    previous = dict(current[0].get("assignment", {}))

    tag = uuid.uuid4().hex[:6]
    new = []
    for i in range(size):
        gid = f"late-{tag}-{i + 1}"
        is_wc = i < wheel
        is_elder = wheel <= i < wheel + elders
        new.append({"pk": PK, "sk": f"GUEST#{gid}", "id": gid,
                    "name": f"{family} guest {i + 1}", "group": family, "side": "late",
                    "age": 70 if is_elder else (60 if is_wc else 35),
                    "wheelchair": is_wc, "needs_warm": is_elder})

    guests = by.get("GUEST", []) + new
    tables = by.get("TABLE", [])
    result = solve(guests, tables, by.get("CONSTRAINT", []), previous=previous)
    if not result["assignment"]:
        return _resp(409, {"error": "No workable plan: " + " ".join(result["issues"]),
                           "issues": result["issues"]})

    with table.batch_writer() as batch:
        for g in new:
            batch.put_item(Item=g)
    table.put_item(Item={"pk": PK, "sk": "ARRANGEMENT#current",
                         "assignment": result["assignment"],
                         "violations": result["violations"],
                         "notes": result["notes"], "cost": result["cost"]})

    tname = {t["id"]: t["name"] for t in tables}
    moved = [{**m, "from_name": tname[m["from"]], "to_name": tname[m["to"]]}
             for m in result.get("moved", [])]
    placed = Counter(tname[result["assignment"][g["id"]]] for g in new)
    summary = (f"{_plural(size, 'new guest')} seated, "
               f"{_plural(len(moved), 'existing guest')} moved.")
    return _resp(200, {"summary": summary, "family": family, "added": size,
                       "moved_count": len(moved), "moved": moved,
                       "new_guest_ids": [g["id"] for g in new],
                       "placed": dict(placed), "violations": result["violations"],
                       "notes": result["notes"], "cost": result["cost"],
                       "ok": result["ok"], "assignment": result["assignment"]})
