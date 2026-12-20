# Kohra (कोहरा): which highway stretch fogs over tonight, and when it's safe to leave

**For a bus dispatcher in Delhi at 7 pm, planning tonight's run to Agra on the Yamuna Expressway.** Kohra shows, for each 20 km stretch and each hour of the night, where dense fog is likely, draws the bus's path through it, and names the earliest departure that avoids it. A short Hindi brief tells the driver the same.

Built during **AWS × WeMakeDevs Winter Hacks, 17–20 Dec 2026**.

**Live on AWS Lambda (Mumbai):** [open the live app](https://m3ilq77sgawgebi2map5z7ztua0etsog.lambda-url.ap-south-1.on.aws/) · **Demo video (2:49):** [https://youtu.be/iR2gouQzdx8](https://youtu.be/iR2gouQzdx8) · **Run it:** [deploy or run locally](#run-it)

[![Watch the 2:49 demo video on YouTube](docs/video-thumbnail.jpg)](https://youtu.be/iR2gouQzdx8)

## Judge this in 60 seconds

- **The moment:** about 04:30 on 16 Dec 2025, buses and cars collided in dense fog near milestone 127 on the Yamuna Expressway (Baldev, Mathura). [13 people died.](https://www.thestatesman.com/india/yamuna-expressway-mathura-accident-bus-car-fire-fog-1503526362.html)
- **What the forecast said that night:** the weather model's own visibility for that stretch stayed at **7–8 km** all night.
- **What Kohra says, from the same forecast data:** dense fog likely on km 100–165 (Mathura, Baldev, Agra) **from 22:00 to 07:00**. A bus leaving at 22:00 gets **WAIT**, and the earliest departure with no dense-fog stretch is **07:00**.
- **Does that hold beyond one night?** Last winter (1 Dec 2025 – 14 Feb 2026), against fog actually reported at two airports:

| Airport | Dense-fog nights | Kohra caught | Forecast visibility caught | Kohra false alarms |
|---|---|---|---|---|
| Delhi (IGI) | 21 of 76 | **20** | 12 | 18 (16 still had fog under 1 km) |
| Lucknow (Amausi) | 24 of 76 | **24** | 16 | 28 (19 still had fog under 1 km) |

Kohra misses fewer fog nights and pays for it with more false alarms. Airport fog is not expressway fog, so this is a sanity check, not proof.

![Kohra on the night of the Mathura pile-up: a bus leaving at 22:00 runs into dense fog from Mathura to Agra, so the verdict is WAIT until 07:00](docs/screenshot.png)

## How it decides (code decides, AI only words)

Radiation fog forms on still winter nights when the air cools to its dew point. For each stretch and hour, Kohra reads three forecast numbers: temperature minus dew point, relative humidity and wind speed ([`src/fog.py`](src/fog.py)).

- **Fog forms** after 2 hours with the gap ≤ 1.0 °C, humidity ≥ 90% and wind ≤ 8 km/h.
- **Fog holds** while the gap stays ≤ 2.0 °C, humidity ≥ 85% and wind ≤ 12 km/h.
- **Amber** ("fog possible") is an hour that meets the second set but has no fog yet.
- A bus is timed through the stretches at 60 km/h. The earliest clear departure is the first hourly departure that meets no red stretch.

These thresholds are Kohra's own, tuned and checked with [`backtest/`](backtest/). They are not an official IMD rule. The 200 m "dense fog" line used for scoring follows IMD's fog categories.

The driver brief starts as a fixed template in Hindi or English ([`src/brief.py`](src/brief.py)). Amazon Bedrock may reword it, but its text is **rejected if it adds or changes any number or drops a place name**. Then the template is used and the page says why.

## Where AWS fits

| AWS piece | What it does in Kohra | Where |
|---|---|---|
| **AWS Lambda** (Python 3.13, Function URL) | Serves the page and the API; runs the fog engine per request | [`src/app.py`](src/app.py) |
| **AWS SAM** (CloudFormation stack `kohra`, ap-south-1) | One template deploys the whole stack; `sam local` runs the same code locally | [`template.yaml`](template.yaml), [`template.local.yaml`](template.local.yaml) |
| **Amazon DynamoDB** | Caches each driver brief (`PK=ROUTE#DEL-AGR`, `SK=BRIEF#…`); repeat requests are served from the table | [`src/store.py`](src/store.py) |
| **Amazon Polly** (Kajal, Hindi and Indian English) | Reads the brief aloud | [`src/brief.py`](src/brief.py) `speak()` |
| **Amazon S3** | Keeps the audio, deleted after 30 days | [`src/store.py`](src/store.py) |
| **Amazon Bedrock** (Nova Lite, `apac.` inference profile) | May reword the brief, behind the number check. Wired in and permitted by the template, but the AWS account is not yet allowed to call Bedrock ("Operation not allowed"), so the live brief uses the template and says why | [`src/brief.py`](src/brief.py) `word_with_bedrock()` |

```mermaid
flowchart LR
  U[Dispatcher] --> F[AWS Lambda<br/>page + /api/plan + /api/brief]
  F --> OM[(Open-Meteo<br/>forecast + historical)]
  F --> E[Fog engine<br/>src/fog.py]
  E --> B{Bedrock wording<br/>numbers checked}
  B -- rejected or unavailable --> T[Hindi/English template]
  B --> P[Amazon Polly] --> S[(Amazon S3 audio)]
  F <--> D[(Amazon DynamoDB<br/>brief cache)]
  BT[backtest/ scripts] --> J[evidence.json] --> F
```

## What's real and what's simulated

- **Real:** all weather data (Open-Meteo forecasts, including the recorded replay nights); the airport fog observations used in the backtest; the crash report.
- **Assumed:** a 60 km/h cruising speed to time the bus; stretch midpoints sampled from a driving route; the dispatcher persona.
- **Not done:** no live traffic, no road-side visibility sensors, one route only.

## Known limits

- **The AWS account, stated plainly.** My own new AWS account's only project shows as Closed, so Kohra is deployed with `sam deploy` on Arka's account (see [Team](#team)), in ap-south-1 (Mumbai). Lambda, the Function URL, DynamoDB, Polly and S3 all run live. **Bedrock is blocked for that account** (every model returns "Operation not allowed"), so the brief falls back to the checked template; the page shows that note under the brief.
- The live stack stays up through judging and is then removed with `sam delete`.
- False alarms are frequent (about half of Kohra's fog calls at the airports did not reach dense fog).
- Fog at an airport is not fog on an expressway; the backtest is a sanity check.
- Thresholds were tuned on one winter and two airports.

## Run it

**Live:** https://m3ilq77sgawgebi2map5z7ztua0etsog.lambda-url.ap-south-1.on.aws/

**Deploy your own copy** (needs AWS SAM CLI and an AWS account with Polly; Bedrock is optional):

```bash
git clone https://github.com/ARYAN10227/kohra && cd kohra
sam build && sam deploy                      # stack "kohra" in ap-south-1; prints KohraUrl
python3 scripts/check_live.py <KohraUrl>     # page, plan, brief, DynamoDB cache, Polly audio from S3
```

Without Bedrock access, deploy with `sam deploy --parameter-overrides UseBedrock=false`.

**Run locally** (needs Docker, AWS SAM CLI and the AWS CLI; no AWS account):

```bash
./scripts/local_up.sh          # DynamoDB Local + sam local start-api
open http://127.0.0.1:3000
```

Tests: `python3 -m unittest discover -s tests`. Rebuild the evidence: `python3 backtest/fetch_data.py && python3 backtest/run.py`.

## Built during the hackathon vs. pre-existing

Everything in this repo was written during the event (17–20 Dec 2026); see the commit history. Nothing was carried over from earlier projects. Used, not written: the Python standard library, boto3 (in the Lambda runtime), AWS SAM CLI and the DynamoDB Local image.

## Team

Team Thor.

- **Aryan Raj** ([@ARYAN10227](https://github.com/ARYAN10227)) — team lead. The idea and the scope, the fog rule, the backtest, the Lambda app and API, the Hindi and English driver brief, the tests, the SAM template and the deploy.
- **Akash Deep** ([@akashdeep62992-star](https://github.com/akashdeep62992-star)) — the demo video edit, testing the app on desktop and phone, and a second voice on what to cut.
- **Arka Prabha** ([@Arzentavis](https://github.com/Arzentavis)) — the AWS account Kohra runs on and help deploying the stack to ap-south-1, plus a second voice on scope.

Every commit here is Aryan's. Akash's and Arka's work — the video, the testing, the AWS account and the deploy — doesn't leave commits behind.

## AI tools used

| Tool | Used for |
|---|---|
| Claude Code (Anthropic) | Research (the event, the data sources, how radiation fog forms); thinking through the idea; and the implementation — the code, tests and docs, written to my direction — plus the script for the demo video's screen recording |
| VoiceStudio (OmniVoice model) | Narration of the demo video: an AI clone of my own voice, from my own recording |

**What we did.** The idea, the scope and every engineering call were ours, not the AI's. I kept it to one route and one screen. When my own AWS account turned out to be closed I kept building on the SAM CLI, then deployed to Arka's account in ap-south-1 and tested every version against the live URL. Akash cut the video down to 2:49 and tested the app with fresh eyes. Claude Code researched and typed to my direction — a helping hand on a four-day clock, not the hand on the wheel.

## Credits and licences

- Weather data: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
- Airport observations: [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/) ASOS/AWOS archive.
- Route geometry: [OSRM](https://project-osrm.org/) on [OpenStreetMap](https://www.openstreetmap.org/copyright) data (ODbL).
- Fog categories: India Meteorological Department.
- Code: [MIT](LICENSE). Built by team Thor: Aryan Raj ([@ARYAN10227](https://github.com/ARYAN10227)), Akash Deep ([@akashdeep62992-star](https://github.com/akashdeep62992-star)) and Arka Prabha ([@Arzentavis](https://github.com/Arzentavis)).
