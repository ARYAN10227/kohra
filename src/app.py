"""Kohra Lambda: serves the page and the JSON API from one Function URL."""

import datetime as dt
import json
import os

import brief
import fog
import store
import weather
from route import CRUISE_KMPH, ROUTE_ID, ROUTE_KM, ROUTE_NAME, STRETCHES

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


class BadRequest(Exception):
    pass


def _response(status, body, content_type="application/json"):
    if not isinstance(body, str):
        body = json.dumps(body, ensure_ascii=False)
    return {
        "statusCode": status,
        "headers": {"content-type": f"{content_type}; charset=utf-8", "cache-control": "no-store"},
        "body": body,
    }


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _nights():
    return json.loads(_read(os.path.join(FIXTURES, "nights.json")))


def _departure(night, depart):
    """'22:00' on night D means D 22:00; '03:00' means D+1 03:00 (nights run 18:00 to 12:00)."""
    try:
        hh, mm = (int(x) for x in depart.split(":"))
        day = dt.date.fromisoformat(night)
    except ValueError as exc:
        raise BadRequest("depart must be HH:MM and night YYYY-MM-DD") from exc
    if not (0 <= hh < 24 and 0 <= mm < 60):
        raise BadRequest("depart out of range")
    if hh < 12:
        day += dt.timedelta(days=1)
    return dt.datetime.combine(day, dt.time(hh, mm))


def tonight(now=None):
    """The night we forecast for: before 10:00 IST it is still last night."""
    now = now or dt.datetime.now(IST)
    day = now.date() if now.hour >= 10 else now.date() - dt.timedelta(days=1)
    return day.isoformat()


def load_hourly(mode, night):
    if mode == "replay":
        nights = _nights()
        if night not in nights:
            raise BadRequest(f"no replay for {night}; choose one of {sorted(nights)}")
        return json.loads(_read(os.path.join(FIXTURES, f"replay_{night}.json")))["hourly"], nights[night]
    start = dt.date.fromisoformat(night)
    hourly = weather.fetch_hourly(STRETCHES, start.isoformat(), (start + dt.timedelta(days=1)).isoformat())
    first, last = f"{start}T18:00", f"{start + dt.timedelta(days=1)}T12:00"
    trimmed = {}
    for sid, h in hourly.items():
        keep = [i for i, t in enumerate(h["time"]) if first <= t <= last]
        trimmed[sid] = {k: [v[i] for i in keep] for k, v in h.items()}
    return trimmed, {"label": f"Tonight ({night}), live forecast", "event": None}


def build_plan(mode, night, depart):
    hourly, meta = load_hourly(mode, night)
    grid = fog.night_grid(hourly)
    advice = fog.advise(grid, _departure(night, depart))
    times = next(iter(grid.values()))
    rows = []
    for s in STRETCHES:
        levels = grid[s["id"]]
        vis = [x["vis"] for x in levels if x["vis"] is not None]
        rows.append({
            **{k: s[k] for k in ("id", "name", "from_km", "to_km")},
            "levels": [x["level"] for x in levels],
            "detail": [{"spread": x["spread"], "rh": x["rh"], "wind": x["wind"], "vis": x["vis"]} for x in levels],
            "forecast_min_vis_m": min(vis) if vis else None,
            "fog_night": fog.fog_night(levels),
        })
    return {
        "route": {"id": ROUTE_ID, "name": ROUTE_NAME, "km": ROUTE_KM, "cruise_kmph": CRUISE_KMPH},
        "mode": mode,
        "night": night,
        "label": meta["label"],
        "event": meta.get("event"),
        "hours": [x["time"] for x in times],
        "rows": rows,
        "advice": advice,
        "rule": {"trigger": fog.TRIGGER, "hold": fog.HOLD, "trigger_hours": fog.TRIGGER_HOURS},
    }


def build_brief(mode, night, depart, lang):
    """Brief text (Bedrock-worded or template), Polly audio in S3, cached in DynamoDB."""
    if lang not in ("hi", "en"):
        raise BadRequest("lang must be hi or en")
    key = store.brief_key(ROUTE_ID, mode, night, depart, lang)
    notes = []
    cached = None
    try:
        cached = store.get_brief(key)
    except Exception as exc:
        notes.append(f"DynamoDB unavailable ({type(exc).__name__})")
    if cached:
        return {
            "text": cached["text"], "source": cached["source"], "reason": cached.get("reason"),
            "audio_url": store.audio_url(cached.get("audio_key")), "lang": lang,
            "served_from": "DynamoDB cache", "notes": notes,
        }

    advice = build_plan(mode, night, depart)["advice"]
    if os.environ.get("USE_BEDROCK", "false") == "true":
        try:
            bedrock = store.client("bedrock-runtime")
            text, source, reason = brief.word_with_bedrock(bedrock, os.environ["BEDROCK_MODEL_ID"], advice, lang)
        except Exception as exc:
            text, source, reason = brief.template(advice, lang), "template", f"Bedrock unavailable ({type(exc).__name__})"
    else:
        text, source, reason = brief.template(advice, lang), "template", "Bedrock off in this copy"

    audio_key = None
    if os.environ.get("USE_POLLY", "true") != "true":
        notes.append("Voice off: Amazon Polly needs a live AWS account, and this copy runs locally")
    else:
        try:
            audio_key = store.save_audio(brief.speak(store.client("polly"), text, lang), text, lang)
        except Exception as exc:
            notes.append(f"Polly audio unavailable ({type(exc).__name__})")
    item = {"text": text, "source": source, "lang": lang}
    if reason:
        item["reason"] = reason
    if audio_key:
        item["audio_key"] = audio_key
    saved = False
    try:
        saved = store.put_brief(key, item)
    except Exception as exc:
        notes.append(f"DynamoDB unavailable ({type(exc).__name__})")
    return {
        "text": text, "source": source, "reason": reason, "audio_url": store.audio_url(audio_key),
        "lang": lang, "served_from": "generated now", "saved": saved, "notes": notes,
    }


def handler(event, context):
    path = event.get("rawPath", "/")
    q = event.get("queryStringParameters") or {}
    try:
        if path in ("/", "/index.html"):
            return _response(200, _read(os.path.join(HERE, "static", "index.html")), "text/html")
        if path == "/api/health":
            return _response(200, {"ok": True, "service": "kohra",
                                   "runtime": os.environ.get("KOHRA_RUNTIME", f"AWS Lambda ({os.environ.get('AWS_REGION', '?')})")})
        if path == "/api/evidence":
            return _response(200, json.loads(_read(os.path.join(FIXTURES, "evidence.json"))))
        if path == "/api/nights":
            return _response(200, {"replays": _nights(), "tonight": tonight()})
        if path == "/api/plan":
            mode = q.get("mode", "replay")
            if mode not in ("replay", "live"):
                raise BadRequest("mode must be replay or live")
            night = q.get("night") or (tonight() if mode == "live" else "2025-12-15")
            return _response(200, build_plan(mode, night, q.get("depart", "22:00")))
        if path == "/api/brief":
            mode = q.get("mode", "replay")
            if mode not in ("replay", "live"):
                raise BadRequest("mode must be replay or live")
            night = q.get("night") or (tonight() if mode == "live" else "2025-12-15")
            return _response(200, build_brief(mode, night, q.get("depart", "22:00"), q.get("lang", "hi")))
        return _response(404, {"error": "not found", "path": path})
    except BadRequest as exc:
        return _response(400, {"error": str(exc)})
    except Exception as exc:  # keep the page alive; the reason shows in the UI and the logs
        print(f"ERROR {path}: {exc!r}")
        return _response(502, {"error": "could not build the plan", "detail": type(exc).__name__})
