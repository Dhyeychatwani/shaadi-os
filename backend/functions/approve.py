import json
import os
import secrets
import time

import boto3
from boto3.dynamodb.conditions import Key

from intent_parser import validate
from botocore.exceptions import ClientError

from ripple_flow import event_updates, schedule_version
from scheduler import plan

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
sfn = boto3.client("stepfunctions")
PK = "WEDDING#demo"


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body)}


def approve_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return _resp(400, {"error": "body must be JSON"})
    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    events = [i for i in items if i["sk"].startswith("EVENT#")]
    vendors = {i["id"]: i["name"] for i in items if i["sk"].startswith("VENDOR#")}
    changes = validate(body.get("changes"), {e["id"] for e in events})
    if not changes:
        return _resp(400, {"error": "no valid changes"})
    try:
        p = plan(events, changes)
    except ValueError as e:
        return _resp(400, {"error": str(e)})
    option = next((o for o in p["options"] if o["key"] == body.get("option_key")), None)
    if not option:
        return _resp(400, {"error": "unknown option_key",
                           "valid": [o["key"] for o in p["options"]]})

    # Exactly-once: refuse a preview made against an older schedule, and let
    # only one approval win per schedule state even if two requests race.
    version = schedule_version(events)
    sent = body.get("base_version")
    if sent is not None and sent != version:
        return _resp(409, {"error": "The schedule changed since this preview. "
                                    "Plan the change again."})
    try:
        table.put_item(Item={"pk": PK, "sk": f"APPROVAL#{version}",
                             "created_at": int(time.time())},
                       ConditionExpression="attribute_not_exists(sk)")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return _resp(409, {"error": "This change was already approved."})
        raise

    run_id = f"r{int(time.time())}{secrets.token_hex(2)}"
    keep = ("id", "name", "vendor", "start", "end", "old_start", "old_end")
    changed = [{k: c.get(k) for k in keep} for c in option["changed"]]
    table.put_item(Item={
        "pk": PK, "sk": f"RUN#{run_id}", "run_id": run_id, "status": "starting",
        "option_key": option["key"], "label": option["label"],
        "trade_off": option["trade_off"], "accepted_conflicts": option["conflicts"],
        "changes": changes, "changed": changed,
        "affected_vendors": option["affected_vendors"],
        "created_at": int(time.time())})
    for v in option["affected_vendors"]:
        token = secrets.token_urlsafe(16)
        table.put_item(Item={"pk": PK, "sk": f"NOTIFY#{run_id}#{v}", "run_id": run_id,
                             "vendor": v, "vendor_name": vendors.get(v, v),
                             "status": "pending", "token": token})
        table.put_item(Item={"pk": f"TOKEN#{token}", "sk": "TOKEN",
                             "run_id": run_id, "vendor": v})

    for u in event_updates(option, changes):
        names = {"#s": "start", "#d": "duration_min"}
        vals = {":s": u["start"], ":d": u["duration_min"]}
        expr = "SET #s = :s, #d = :d"
        if "deadline_end" in u:
            names["#e"] = "deadline_end"
            vals[":e"] = u["deadline_end"]
            expr += ", #e = :e"
        table.update_item(Key={"pk": PK, "sk": f"EVENT#{u['id']}"},
                          UpdateExpression=expr, ExpressionAttributeNames=names,
                          ExpressionAttributeValues=vals)

    ex = sfn.start_execution(stateMachineArn=os.environ["STATE_MACHINE_ARN"],
                             name=run_id, input=json.dumps({"run_id": run_id}))
    return _resp(200, {"run_id": run_id, "execution": ex["executionArn"],
                       "affected_vendors": option["affected_vendors"],
                       "trade_off": option["trade_off"]})
