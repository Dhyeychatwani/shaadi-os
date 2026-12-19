import json
import os

import boto3
from boto3.dynamodb.conditions import Key

from seating_solver import validate_assignment

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body)}


def validate_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return _resp(400, {"error": "body must be JSON"})
    assignment = body.get("assignment")
    if not isinstance(assignment, dict) or not assignment:
        return _resp(400, {"error": "send {\"assignment\": {guest_id: table_id}}"})
    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    by = {}
    for it in items:
        by.setdefault(it["sk"].split("#")[0], []).append(it)
    res = validate_assignment(assignment, by.get("GUEST", []),
                              by.get("TABLE", []), by.get("CONSTRAINT", []))
    saved = False
    if body.get("save") and res["ok"]:
        table.update_item(
            Key={"pk": PK, "sk": "ARRANGEMENT#current"},
            UpdateExpression="SET assignment = :a, violations = :v, notes = :n, cost = :c",
            ExpressionAttributeValues={":a": res["assignment"], ":v": res["violations"],
                                       ":n": res["notes"], ":c": res["cost"]})
        saved = True
    res["saved"] = saved
    return _resp(200, res)
