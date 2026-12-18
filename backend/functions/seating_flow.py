import json
import os
import re
import uuid

import boto3
from boto3.dynamodb.conditions import Key

from seating_solver import solve, diagnose

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
sfn = boto3.client("stepfunctions")
PK = "WEDDING#demo"


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body)}


def _load():
    kw = {"KeyConditionExpression": Key("pk").eq(PK)}
    items = []
    while True:
        res = table.query(**kw)
        items += res["Items"]
        if "LastEvaluatedKey" not in res:
            break
        kw["ExclusiveStartKey"] = res["LastEvaluatedKey"]
    by = {}
    for it in items:
        by.setdefault(it["sk"].split("#")[0], []).append(it)
    return by


def validate_handler(event, context):
    by = _load()
    guests, tables = by.get("GUEST", []), by.get("TABLE", [])
    issues = diagnose(guests, tables)
    if not guests:
        issues.append("No guests found. Press Reset demo first.")
    return {"issue_count": len(issues), "cause": " ".join(issues),
            "guest_count": len(guests), "table_count": len(tables)}


def solve_step_handler(event, context):
    by = _load()
    guests = by.get("GUEST", [])
    r = solve(guests, by.get("TABLE", []), by.get("CONSTRAINT", []))
    if not r["assignment"]:
        raise Exception("Solver returned no plan: " + " ".join(r["issues"]))
    return {"ok": r["ok"], "assignment": r["assignment"],
            "violations": r["violations"], "notes": r["notes"],
            "cost": int(r["cost"]), "guest_count": len(guests)}


def explain_handler(event, context):
    n = int(event["guest_count"])
    viol, notes = event["violations"], event["notes"]
    split = [x for x in notes if "is split" in x]
    warm = [x for x in notes if "needs a warm" in x]
    if viol:
        parts = [f"{len(viol)} hard rule(s) could not be met."]
    else:
        parts = [f"All {n} guests seated. Every hard rule holds."]
    if split:
        parts.append(f"{len(split)} group(s) had to be split across tables.")
    if warm:
        parts.append(f"{len(warm)} elder(s) could not get a draft-free table.")
    return {**event, "summary": " ".join(parts)}


def save_handler(event, context):
    table.put_item(Item={"pk": PK, "sk": "ARRANGEMENT#current",
                         "assignment": event["assignment"],
                         "violations": event["violations"],
                         "notes": event["notes"], "cost": int(event["cost"])})
    return {**event, "saved": True}


def start_handler(event, context):
    name = uuid.uuid4().hex
    sfn.start_execution(stateMachineArn=os.environ["STATE_MACHINE_ARN"],
                        name=name, input="{}")
    return _resp(202, {"execution_id": name})


def status_handler(event, context):
    eid = (event.get("pathParameters") or {}).get("id", "")
    if not re.fullmatch(r"[0-9a-f]{32}", eid):
        return _resp(400, {"error": "Bad execution id."})
    arn = os.environ["STATE_MACHINE_ARN"].replace(":stateMachine:", ":execution:") + ":" + eid
    try:
        d = sfn.describe_execution(executionArn=arn)
    except sfn.exceptions.ExecutionDoesNotExist:
        return _resp(404, {"error": "Execution not found."})
    hist = sfn.get_execution_history(executionArn=arn, maxResults=100)
    steps = [e["stateEnteredEventDetails"]["name"] for e in hist["events"]
             if "stateEnteredEventDetails" in e]
    out = {"status": d["status"], "steps": steps}
    if d["status"] == "SUCCEEDED":
        o = json.loads(d.get("output") or "{}")
        o.pop("assignment", None)
        out["result"] = o
    if d["status"] in ("FAILED", "TIMED_OUT", "ABORTED"):
        out["error"] = d.get("error")
        out["cause"] = d.get("cause")
    return _resp(200, out)
