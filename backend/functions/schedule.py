import json
import os

import boto3
from boto3.dynamodb.conditions import Key

from scheduler import plan

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body)}


def preview_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return _resp(400, {"error": "body must be JSON"})
    changes = body.get("changes", [])
    if not isinstance(changes, list):
        return _resp(400, {"error": "changes must be a list"})
    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    events = [i for i in items if i["sk"].startswith("EVENT#")]
    try:
        return _resp(200, plan(events, changes))
    except ValueError as e:
        return _resp(400, {"error": str(e)})
