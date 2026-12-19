# Kohra: rules for AI coding agents

Kohra tells a bus dispatcher which stretch of the Delhi–Agra Yamuna Expressway is likely to fog over tonight, hour by hour, and the earliest departure that avoids it. Built during AWS × WeMakeDevs Winter Hacks (17–20 Dec 2026).

## Stack
- One Python 3.13 Lambda (`src/app.py`) serves the page and the JSON API from a Function URL. Deployed with AWS SAM (`template.yaml`, region ap-south-1).
- Python standard library and boto3 only. No third-party packages in `src/`.
- DynamoDB (single table, `PK`/`SK`), S3 for Polly audio, Polly for the Hindi brief, Bedrock only to word the brief.
- Frontend: one `src/static/index.html`, plain JS and CSS, no build step.

## Rules
- Code decides; AI only writes words. The fog rule and departure advice are deterministic. Bedrock text is rejected unless every number in it matches the computed facts; then the template is used, and the page says so.
- Never commit keys, tokens or `.env` files.
- Files in `src/fixtures/` and `backtest/data/` are recorded data: never edit them by hand.
- Every new rule or function gets a test in `tests/` (run with `python3 -m unittest`).
- Commit messages are plain descriptions of the change. No Co-Authored-By or "Generated with" lines.
- Keep it to one route and one screen. Check the cut list in README before adding features.
