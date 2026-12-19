import json
import os

import boto3
from boto3.dynamodb.conditions import Key

from intent_parser import parse
from ripple_flow import schedule_version
from scheduler import plan

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"
USE_BEDROCK = os.environ.get("USE_BEDROCK", "false").lower() == "true"
MODEL = os.environ.get("BEDROCK_MODEL", "apac.amazon.nova-micro-v1:0")


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body)}


def ripple_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return _resp(400, {"error": "body must be JSON"})
    text = str(body.get("text") or "").strip()
    if not text:
        return _resp(400, {"error": "send {\"text\": \"...\"}"})
    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    events = [i for i in items if i["sk"].startswith("EVENT#")]
    parsed = parse(text, events, USE_BEDROCK, MODEL)
    out = {k: parsed[k] for k in ("parser", "fallback_reason", "changes", "unmatched")}
    out["base_version"] = schedule_version(events)
    try:
        out["plan"] = plan(events, parsed["changes"]) if parsed["changes"] else None
    except ValueError as e:
        return _resp(400, {"error": str(e)})
    return _resp(200, out)
