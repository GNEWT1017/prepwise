# Requirements Checklist: PrepWise

## Presentation Tier
- [x] Flask/Jinja pages with shared layout: `templates/base.html` extended by every page
- [x] Custom CSS, consistent colors and typography: `static/style.css` (no framework)
- [x] Meaningful JavaScript: form validation + fetch() for AI insights: `static/app.js`
- [x] Usable on computer and phone: responsive grid, tables stack into cards under 700px

## Application Tier
- [x] 3+ routes with at least one POST: `/`, `/items`, `/log`, `/export.csv`, plus POST `/items`, `/log`, `/api/insights`
- [x] Business logic in Python: `logic.py` (waste cost, prep suggestions, weather factors)
- [x] Input validation and friendly errors: `validation.py`, flash messages, custom 400/404/500 pages

## Data Tier
- [x] Data saved between sessions in SQLite: `db.py` (items, prep_logs; create/read/update)

## Configuration and Security
- [x] Secrets from environment variables: `config.py`
- [x] `.env` used locally and listed in `.gitignore`
- [x] `.env.example` with placeholders
- [x] No external calls from JavaScript: only `fetch("/api/insights")` to our own Flask server

## Integration
- [x] AI API (gpt-5.4-nano) with a clear business purpose (waste-reduction advice)
- [x] Third-party non-AI API: Open-Meteo weather (bonus)
- [x] CSV export

## GitHub and Documentation
- [ ] New GitHub repo created just for this project (YOU do this)
- [ ] Repo public or instructor added as collaborator (YOU do this)
- [x] README.md with description, install/run steps, environment variables

## Bonus
- [x] SQLite database with create, read and update (+5)
- [x] Third-party API other than AI: Open-Meteo (+5)
