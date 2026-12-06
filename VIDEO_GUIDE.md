# PrepWise Video Guide (8 to 12 minutes)

Use these as **talking points, not a script**. The rubric penalizes reading word for word. Practice each section out loud 2 or 3 times in your own words. Target about 10 minutes.

## Before you record (checklist)
- Load sample data (button on the dashboard) so the demo looks real; keep the weather location set in `.env`
- Do a dry run of the AI button so you know it works with the class key
- Close any window showing `.env`. **Never show `.env` or the key.** Show `.env.example` only
- Run `git log -p | grep -i "sk-"` and check the repo has no `.env`
- Open in tabs: the app, `docs/architecture.png`, VS Code with the files below
- Have a phone-size browser window ready (DevTools device mode)

---
## PART 1: SALES PITCH (about 4.5 min)

### 1. The problem (about 45s)
- Who: owners of small cafés and restaurants (one to three locations), who decide prep amounts from gut feeling
- Cost: over-prep means food thrown away (money already spent on ingredients and labor); under-prep means sold-out items and lost sales
- Add one real-feeling example from your sample data: "my Latte line wasted about $124 in a week"
- Tip: say a personal or believable story ("imagine opening at 6am and guessing how many muffins to bake")

### 2. The solution: live demo (about 2 min)
1. Dashboard: point to 7-day waste cost, revenue, "where the waste is coming from" bars
2. Tomorrow's prep plan: explain the "Why" column (same-weekday average, sell-out buffer, weather)
3. Forecast card: weather feeds the plan (hot day = more cold brew)
4. Daily Log: add an entry for today; show waste shown instantly; **try a bad input** (leave Sold blank) to show the friendly error
5. Edit an existing entry (Update button)
6. Click **Get AI insights**; read one or two of the actions in your own words
7. Export CSV; open it
8. Shrink to phone view to show it works on a phone

### 3. Security (about 30s)
- API keys live in environment variables, never in code or GitHub
- The browser never touches the AI or weather services; everything goes through the server
- Every form is validated twice (browser and server), forms have CSRF protection, database queries are parameterized
- Only totals and item names are sent to the AI, never customer data

### 4. Integrations (about 30s)
- Now: Open-Meteo weather, AI model, CSV export
- Future ideas: pull sales automatically from a point-of-sale system (Square/Toast), email or text the prep plan every morning, supplier ordering

### 5. The close (about 30s)
- Saves money on food cost, prevents sell-outs, takes two minutes a day, works on a phone
- Finish with a confident one-liner, e.g. "PrepWise pays for itself the first week you stop throwing out a tray of muffins"
- (If you want a statistic, look one up and cite the source; don't make one up.)

---
## PART 2: TECHNICAL TOUR (about 5 min)
Rule: for every file say **what it does, why you wrote it that way, how it connects**.

### 1. Visual overview (about 30s) · show `docs/architecture.png`
- Trace an arrow aloud: browser → Flask → SQLite, and Flask → weather/AI

### 2. N-tier architecture (about 60s)
- **Presentation** (`templates/`, `static/`): what the user sees; `base.html` is the shared layout every page extends via `{% extends %}`; `app.js` handles validation and fetch
- **Application** (`app.py`, `logic.py`, `validation.py`, `integrations.py`): the decisions. Explain why `logic.py` is pure Python with no Flask: easy to test (mention `tests/`)
- **Data** (`db.py`): SQLite; show `SCHEMA` (two tables, a foreign key, a UNIQUE on item+date, CHECK constraints) and `get_db()` (one connection per request stored on `g`, closed in teardown)

### 3. Request-response trace (about 90s) · "Save entry" on the Daily Log
1. `log.html`: the form; `data-validate` attribute
2. `app.js` submit handler: checks required/number/whole number, blocks submit and shows message if bad
3. Browser sends POST `/log` with the CSRF token
4. `app.py` `before_request` CSRF check → `log()` route
5. `validation.py` `clean_*` functions: server never trusts the browser; raises `ValidationError` → flash message
6. SQL upsert `INSERT ... ON CONFLICT DO UPDATE`: explain it creates or updates, with `?` placeholders (prevents SQL injection)
7. `logic.waste_units()` computes waste; route flashes result and `redirect`s (Post/Redirect/Get so refresh doesn't resubmit)
8. `GET /log` renders `log.html` with the table; waste column comes from `logic.py`

### 4. Environment variable design (about 45s)
- Open `.env.example`; explain each variable
- `config.py`: `load_dotenv()` then `os.environ.get`; `.env` is in `.gitignore`; `create_app` refuses to start without `SECRET_KEY`
- Why: secrets in code get leaked through GitHub; the same code runs on any machine with different settings

### 5. Integrations (about 60s) · `integrations.py`
- `get_forecast`: sends lat/lon, gets daily high and rain chance; 6-second timeout; 30-minute cache; wraps failures in `IntegrationError`
- `ai_insights`: builds a prompt from aggregated numbers only; sends to the model; reads `choices[0].message.content`
- Failure demo (say or show): the dashboard shows a yellow notice and still works; `/api/insights` returns a friendly JSON message with status 502 and `app.js` displays it
- Mention `app.js` calls only `/api/insights` on our server, never the AI directly

### 6. Security choices (about 30s)
- Validation in `validation.py` with min/max ranges; friendly error handlers (400/404/500)
- CSRF tokens, Content-Security-Policy header, parameterized SQL, Jinja auto-escaping
- Secrets only in environment variables

---
## Closing line (10s)
Recap in one sentence: what it does, who it helps, and that it is built in three tiers with secure integrations.

## Timing cheat sheet
Problem 0:45 · Demo 2:00 · Security 0:30 · Integrations 0:30 · Close 0:30 · Overview 0:30 · Tiers 1:00 · Trace 1:30 · Env 0:45 · Integrations code 1:00 · Security code 0:30 ≈ **9:30 to 10:00**

## Likely points graders look for
Explain *why*, not just *where*. Say "this connects to…" often. Don't scroll silently. Use bonus language: "this is the database bonus (create, read, update)" and "this is the third-party API bonus."
