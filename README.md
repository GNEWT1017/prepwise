# PrepWise

**Prep smarter, waste less.** PrepWise helps small restaurants and cafés decide how much food to prepare each day. Owners log what they prepared and sold; PrepWise calculates the cost of waste, recommends tomorrow's prep quantities (adjusted for the weather forecast), and uses AI to turn the numbers into three plain-English actions.

## Features
- Menu items with cost, price and weather sensitivity
- Daily prep/sold log (create + update) with automatic waste and cost math
- Dashboard: 7-day waste cost, revenue, top sources of waste
- Tomorrow's prep plan using same-weekday averages, sell-out buffer and weather rules
- **Open-Meteo** weather forecast (third-party API, no key needed)
- **AI coach** (gpt-5.4-nano) giving short, specific actions
- CSV export, mobile-friendly design, sample data button for demos

## Tech
Python, Flask, Jinja, SQLite, vanilla JavaScript, custom CSS. See `docs/architecture.png`.

## Install and run
```bash
git clone <your-repo-url> && cd prepwise
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then edit .env with real values
python app.py                     # open http://127.0.0.1:5000
```
Run the tests: `python -m pytest -q`

## Environment variables (see `.env.example`)
| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Signs session cookies / CSRF tokens (required). Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ASSIGNMENT_KEY` | Your personal key from the class genkey page; PrepWise exchanges it for the ChatGPT key via the class server |
| `OPENAI_API_KEY` | Optional: a ChatGPT key to use directly (leave blank to use `ASSIGNMENT_KEY`) |
| `OPENAI_MODEL` | Defaults to `gpt-5.4-nano` |
| `OPENAI_BASE_URL` | Optional custom API base URL |
| `DATABASE_PATH` | SQLite file (default `prepwise.db`) |
| `LOCATION_NAME`, `LATITUDE`, `LONGITUDE` | Location for the weather forecast |

`.env` is listed in `.gitignore` and must never be committed.

## Project layout
```
app.py            routes, CSRF, error handlers
logic.py          business logic (waste, suggestions, weather rules)
validation.py     server-side input validation
integrations.py   Open-Meteo + AI calls (via requests), with error handling
db.py             SQLite connection and schema
config.py         loads environment variables
templates/        Jinja pages (base.html shared layout)
static/           style.css, app.js
tests/            pytest suite
```
