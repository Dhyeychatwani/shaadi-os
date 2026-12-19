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
         "RUN": "runs", "NOTIFY": "notifications", "MAIL": "mails"}


def _num(o):
    if isinstance(o, Decimal):
        return int(o) if o % 1 == 0 else float(o)
    raise TypeError


def _resp(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, default=_num)}


def _all_items():
    kw = {"KeyConditionExpression": Key("pk").eq(WEDDING_PK)}
    items = []
    while True:
        res = table.query(**kw)
        items += res["Items"]
        if "LastEvaluatedKey" not in res:
            return items
        kw["ExclusiveStartKey"] = res["LastEvaluatedKey"]


def seed_handler(event, context):
    old = _all_items()
    with table.batch_writer() as b:
        for i in old:
            b.delete_item(Key={"pk": i["pk"], "sk": i["sk"]})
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
        it.pop("token", None)
        kind = KINDS.get(it["sk"].split("#")[0])
        if kind:  # internal items such as approval locks are not returned
            out[kind].append(it)
    return _resp(200, out)