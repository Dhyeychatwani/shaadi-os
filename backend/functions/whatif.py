import json
import os

import boto3
from boto3.dynamodb.conditions import Key

from scheduler import breaking_points

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body)}


def whatif_handler(event, context):
    """Read-only. Replays the day with one event running 0..max_min late and reports
    the minute each rule breaks. Nothing is written, nobody is notified."""
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return _resp(400, {"error": "body must be JSON"})
    event_id = str(body.get("event") or "baraat")
    try:
        max_min = int(body.get("max_min", 240))
    except (TypeError, ValueError):
        return _resp(400, {"error": "max_min must be a number"})
    max_min = max(10, min(max_min, 480))
    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    events = [i for i in items if i["sk"].startswith("EVENT#")]
    try:
        return _resp(200, breaking_points(events, event_id, max_min))
    except ValueError as e:
        return _resp(400, {"error": str(e)})
