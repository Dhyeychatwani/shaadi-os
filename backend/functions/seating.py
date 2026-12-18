import json
import os

import boto3
from boto3.dynamodb.conditions import Key

from seating_solver import solve

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"


def solve_handler(event, context):
    items = table.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    by = {}
    for it in items:
        by.setdefault(it["sk"].split("#")[0], []).append(it)
    result = solve(by.get("GUEST", []), by.get("TABLE", []), by.get("CONSTRAINT", []))
    if result["assignment"]:
        table.put_item(Item={"pk": PK, "sk": "ARRANGEMENT#current",
                             "assignment": result["assignment"],
                             "violations": result["violations"],
                             "notes": result["notes"], "cost": result["cost"]})
    return {"statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(result)}
