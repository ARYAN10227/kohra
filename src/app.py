"""Kohra Lambda: serves the page and the JSON API from one Function URL."""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _response(status, body, content_type="application/json"):
    if not isinstance(body, str):
        body = json.dumps(body, ensure_ascii=False)
    return {
        "statusCode": status,
        "headers": {"content-type": f"{content_type}; charset=utf-8"},
        "body": body,
    }


def _page():
    with open(os.path.join(HERE, "static", "index.html"), encoding="utf-8") as f:
        return f.read()


def handler(event, context):
    path = event.get("rawPath", "/")
    if path in ("/", "/index.html"):
        return _response(200, _page(), "text/html")
    if path == "/api/health":
        return _response(200, {"ok": True, "service": "kohra"})
    return _response(404, {"error": "not found", "path": path})
