import json
import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

from sample_data import build_wedding

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
WEDDING_PK = "WEDDING#demo"
KINDS = {"GUEST": "guests", "TABLE": "tables", "EVENT": "events",
         "VENDOR": "vendors", "CONSTRAINT": "constraints","ARRANGEMENT": "arrangements",
         "RUN": "runs", "NOTIFY": "notifications"}


def _num(o):
    if isinstance(o, Decimal):
        return int(o) if o % 1 == 0 else float(o)
    raise TypeError


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, default=_num)}


def seed_handler(event, context):
    items = build_wedding()
    with table.batch_writer() as batch:
        for it in items:
            batch.put_item(Item={"pk": WEDDING_PK, **it})
    return _resp(200, {"seeded": len(items)})


def get_wedding_handler(event, context):
    res = table.query(KeyConditionExpression=Key("pk").eq(WEDDING_PK))
    out = {v: [] for v in KINDS.values()}
    for it in res["Items"]:
        it.pop("pk", None)
        out[KINDS[it["sk"].split("#")[0]]].append(it)
    return _resp(200, out)