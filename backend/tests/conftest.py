import os
import sys

import boto3
import pytest
from boto3.dynamodb.conditions import Key
from moto import mock_aws

os.environ.setdefault("TABLE_NAME", "test")
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-southeast-2")
os.environ.setdefault("STATE_MACHINE_ARN", "arn:aws:states:ap-southeast-2:123456789012:stateMachine:m")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "functions"))

from sample_data import build_wedding  # noqa: E402

PK = "WEDDING#demo"


class FakeSfn:
    def __init__(self):
        self.started = []

    def start_execution(self, **kw):
        self.started.append(kw)
        return {"executionArn": "arn:fake:execution"}


@pytest.fixture
def env(monkeypatch):
    """A real (moto) DynamoDB table seeded with the demo wedding.
    Only Step Functions is faked, so conditional writes behave like AWS."""
    import approve, ripple, rsvp, vendor_confirm, wedding, whatif  # noqa: E401
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="ap-southeast-2")
        tbl = ddb.create_table(
            TableName="test",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"},
                       {"AttributeName": "sk", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"},
                                  {"AttributeName": "sk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST")
        with tbl.batch_writer() as b:
            for it in build_wedding():
                b.put_item(Item={"pk": PK, **it})
        sfn = FakeSfn()
        for mod in (approve, ripple, rsvp, vendor_confirm, wedding, whatif):
            monkeypatch.setattr(mod, "table", tbl)
        monkeypatch.setattr(approve, "sfn", sfn)
        yield tbl, sfn


def items_by_prefix(tbl, prefix):
    res = tbl.query(KeyConditionExpression=Key("pk").eq(PK))["Items"]
    return [i for i in res if i["sk"].startswith(prefix)]
