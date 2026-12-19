import os
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

from ripple_flow import vendor_message

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
sns = boto3.client("sns")
PK = "WEDDING#demo"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _save_mail(run_id, key, to, subject, body, link=None):
    item = {"pk": PK, "sk": f"MAIL#{run_id}#{key}", "run_id": run_id, "to": to,
            "subject": subject, "body": body, "created_at": _now()}
    if link:
        item["link"] = link
    table.put_item(Item=item)


def _notifications(run_id):
    return table.query(KeyConditionExpression=Key("pk").eq(PK)
                       & Key("sk").begins_with(f"NOTIFY#{run_id}#"))["Items"]


def _set_run(run_id, status):
    table.update_item(Key={"pk": PK, "sk": f"RUN#{run_id}"},
                      UpdateExpression="SET #s = :s",
                      ExpressionAttributeNames={"#s": "status"},
                      ExpressionAttributeValues={":s": status})


def notify_handler(event, context):
    run_id = event["run_id"]
    run = table.get_item(Key={"pk": PK, "sk": f"RUN#{run_id}"})["Item"]
    for n in _notifications(run_id):
        link = f"{os.environ['API_URL']}/v/{n['token']}"
        subject = f"[{n['vendor_name']}] Wedding schedule changed - please confirm"[:99]
        body = vendor_message(n["vendor_name"], run["changed"], n["vendor"], link)
        sns.publish(TopicArn=os.environ["TOPIC_ARN"], Subject=subject, Message=body)
        _save_mail(run_id, n["vendor"], n["vendor_name"], subject, body, link)
        table.update_item(Key={"pk": PK, "sk": n["sk"]},
                          UpdateExpression="SET notified_at = :t",
                          ExpressionAttributeValues={":t": _now()})
    _set_run(run_id, "waiting_for_confirmations")
    return {"run_id": run_id}


def check_handler(event, context):
    run_id = event["run_id"]
    pending = [n["vendor"] for n in _notifications(run_id) if n["status"] == "pending"]
    return {"run_id": run_id, "pending_count": len(pending), "pending": pending}


def escalate_handler(event, context):
    run_id = event["run_id"]
    pend = [n for n in _notifications(run_id) if n["status"] == "pending"]
    if not pend:
        return {"run_id": run_id, "escalated": []}
    bk = {v["id"]: v.get("backup") for v in table.query(
        KeyConditionExpression=Key("pk").eq(PK) & Key("sk").begins_with("VENDOR#"))["Items"]}
    names = ", ".join(n["vendor_name"] + (f" (backup: {bk[n['vendor']]})" if bk.get(n["vendor"]) else "")
                      for n in pend)
    subject = f"ESCALATION ({run_id}): vendors have not confirmed"
    body = (f"Run {run_id}: no confirmation yet from: {names}.\n"
            f"Call them directly before the changed timings start.\n\n- Shaadi OS")
    sns.publish(TopicArn=os.environ["TOPIC_ARN"], Subject=subject, Message=body)
    _save_mail(run_id, "escalation", "Planner", subject, body)
    for n in pend:
        table.update_item(Key={"pk": PK, "sk": n["sk"]},
                          UpdateExpression="SET escalated = :t",
                          ExpressionAttributeValues={":t": True})
    _set_run(run_id, "escalated")
    return {"run_id": run_id, "escalated": [n["vendor"] for n in pend]}
