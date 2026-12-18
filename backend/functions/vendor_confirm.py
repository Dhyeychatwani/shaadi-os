import html
import os
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

from ripple_flow import vendor_lines

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
PK = "WEDDING#demo"
HEAD = ('<!doctype html><html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Shaadi OS</title><style>'
        'body{font-family:system-ui,sans-serif;max-width:480px;margin:40px auto;padding:0 16px}'
        'button{font-size:18px;padding:12px 20px;border:0;border-radius:8px;'
        'background:#b4232a;color:#fff}li{margin:8px 0}</style></head><body>')


def _page(code, body):
    return {"statusCode": code,
            "headers": {"Content-Type": "text/html; charset=utf-8"},
            "body": HEAD + body + "</body></html>"}


def confirm_handler(event, context):
    token = (event.get("pathParameters") or {}).get("token", "")
    method = event["requestContext"]["http"]["method"]
    t = table.get_item(Key={"pk": f"TOKEN#{token}", "sk": "TOKEN"}).get("Item")
    if not t:
        return _page(404, "<h2>Link not found</h2>")
    run_id, vendor = t["run_id"], t["vendor"]
    key = {"pk": PK, "sk": f"NOTIFY#{run_id}#{vendor}"}
    n = table.get_item(Key=key)["Item"]
    run = table.get_item(Key={"pk": PK, "sk": f"RUN#{run_id}"})["Item"]
    lis = "".join(f"<li>{html.escape(x)}</li>" for x in vendor_lines(run["changed"], vendor))
    name = html.escape(n["vendor_name"])

    if n["status"] == "confirmed":
        return _page(200, f"<h2>Already confirmed</h2><p>Thanks {name}.</p><ul>{lis}</ul>")
    if method == "POST":
        table.update_item(Key=key, UpdateExpression="SET #s = :s, confirmed_at = :t",
                          ExpressionAttributeNames={"#s": "status"},
                          ExpressionAttributeValues={
                              ":s": "confirmed",
                              ":t": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        rest = table.query(KeyConditionExpression=Key("pk").eq(PK)
                           & Key("sk").begins_with(f"NOTIFY#{run_id}#"))["Items"]
        if all(x["status"] == "confirmed" for x in rest):
            table.update_item(Key={"pk": PK, "sk": f"RUN#{run_id}"},
                              UpdateExpression="SET #s = :s",
                              ExpressionAttributeNames={"#s": "status"},
                              ExpressionAttributeValues={":s": "all_confirmed"})
        return _page(200, f"<h2>Confirmed. Thank you, {name}.</h2><ul>{lis}</ul>")
    return _page(200, f"<h2>Hello {name}</h2><p>Your updated timings:</p><ul>{lis}</ul>"
                      '<form method="post"><button type="submit">Confirm</button></form>')
