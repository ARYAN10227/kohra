"""AWS clients and the DynamoDB cache of generated briefs. All optional: when boto3 or the
table is unavailable (local dev), callers fall back and say so."""

import datetime as dt
import hashlib
import os

_clients = {}


def client(name):
    if name not in _clients:
        import boto3  # in the Lambda runtime; not needed for local dev or tests

        region = os.environ.get("AWS_REGION", "ap-south-1")
        if name == "s3":
            # Regional endpoint: presigned audio links for a new bucket fail on the global one.
            _clients[name] = boto3.client(name, region_name=region,
                                          endpoint_url=f"https://s3.{region}.amazonaws.com")
        else:
            _clients[name] = boto3.client(name, region_name=region)
    return _clients[name]


def table():
    name = os.environ.get("TABLE_NAME")
    if not name:
        return None
    import boto3

    region = os.environ.get("AWS_REGION", "ap-south-1")
    endpoint = os.environ.get("DYNAMODB_ENDPOINT")
    if endpoint:  # DynamoDB Local: any credentials work, and nothing leaves this machine
        res = boto3.resource("dynamodb", region_name=region, endpoint_url=endpoint,
                             aws_access_key_id="local", aws_secret_access_key="local")
    else:
        res = boto3.resource("dynamodb", region_name=region)
    return res.Table(name)


def brief_key(route_id, mode, night, depart, lang, now=None):
    sk = f"BRIEF#{mode}#{night}#{depart}#{lang}"
    if mode == "live":  # forecasts change: cache live briefs for the current hour only
        now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
        sk += now.strftime("#%Y-%m-%dT%H")
    return {"PK": f"ROUTE#{route_id}", "SK": sk}


def get_brief(key):
    t = table()
    if t is None:
        return None
    return t.get_item(Key=key).get("Item")


def put_brief(key, item):
    t = table()
    if t is None:
        return False
    t.put_item(Item={**key, **item, "created_at": dt.datetime.now(dt.timezone.utc).isoformat()})
    return True


def save_audio(mp3, text, lang):
    bucket = os.environ.get("AUDIO_BUCKET")
    if not bucket:
        return None
    key = f"audio/{lang}/{hashlib.sha1(text.encode('utf-8')).hexdigest()}.mp3"
    client("s3").put_object(Bucket=bucket, Key=key, Body=mp3, ContentType="audio/mpeg")
    return key


def audio_url(key, seconds=3600):
    bucket = os.environ.get("AUDIO_BUCKET")
    if not (bucket and key):
        return None
    return client("s3").generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=seconds)
