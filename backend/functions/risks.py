import json
import os

import boto3
from boto3.dynamodb.conditions import Key

from scheduler import risks

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"


def risks_handler(event, context):
    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    events = [i for i in items if i["sk"].startswith("EVENT#")]
    names = {i["id"]: i["name"] for i in items if i["sk"].startswith("VENDOR#")}
    try:
        body = risks(events, vendor_names=names)
        code = 200
    except ValueError as e:
        body, code = {"error": str(e)}, 400
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, default=str)}
