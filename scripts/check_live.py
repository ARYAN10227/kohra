"""Check a deployed (or local) Kohra end to end.

Usage: python3 scripts/check_live.py https://<function-url>/
       python3 scripts/check_live.py http://127.0.0.1:3000/

Prints what each AWS piece did, so a deploy can be confirmed before recording.
"""

import json
import os
import ssl
import sys
import urllib.request

CTX = ssl.create_default_context(cafile="/etc/ssl/cert.pem" if os.path.exists("/etc/ssl/cert.pem") else None)


def get(url):
    with urllib.request.urlopen(url, timeout=60, context=CTX) as res:
        return res.status, res.read()


def api(base, path):
    status, body = get(base + path)
    return status, json.loads(body)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = sys.argv[1].rstrip("/")
    ok = True

    status, health = api(base, "/api/health")
    print(f"health      {status}  runtime: {health.get('runtime')}")

    status, page = get(base + "/")
    print(f"page        {status}  {'Kohra' in page.decode()}")

    q = "mode=replay&night=2025-12-15&depart=22:00"
    status, plan = api(base, f"/api/plan?{q}")
    a = plan["advice"]
    print(f"plan        {status}  {a['verdict']} on {[l['id'] for l in a['red']]}, earliest clear {a['earliest_clear']}")
    ok &= a["verdict"] == "wait"

    for lang in ("hi", "en"):
        for attempt in (1, 2):
            status, b = api(base, f"/api/brief?{q}&lang={lang}")
            print(f"brief {lang} #{attempt} {status}  {b['source']} ({b.get('reason') or 'ok'}) | "
                  f"{b['served_from']} | saved={b.get('saved')} | audio={'yes' if b.get('audio_url') else 'no'}")
            for note in b.get("notes", []):
                print(f"            note: {note}")
        if b.get("audio_url"):
            astatus, audio = get(b["audio_url"])
            print(f"audio {lang}    {astatus}  {len(audio)} bytes from S3")
            ok &= astatus == 200 and len(audio) > 1000

    status, live = api(base, "/api/nights")
    night = live["tonight"]
    status, lp = api(base, f"/api/plan?mode=live&night={night}&depart=22:00")
    print(f"live        {status}  tonight {night}: {lp['advice']['verdict']}")

    print("\nALL GOOD" if ok else "\nSOMETHING FAILED: read the lines above")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
