"""Integrations: Open-Meteo weather API and the OpenAI-compatible AI API.

Both are called ONLY from the server. The browser never sees an API key and
never talks to an outside service directly.
"""
import logging
import time
import requests

log = logging.getLogger("prepwise")

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
_weather_cache = {"at": 0.0, "key": None, "data": None}
CACHE_SECONDS = 30 * 60


class IntegrationError(Exception):
    """Raised with a friendly message when an outside service fails."""


def get_forecast(lat, lon, days=3):
    """Return a list of {date, high_f, rain_pct} or raise IntegrationError."""
    key = (round(lat, 3), round(lon, 3), days)
    if _weather_cache["key"] == key and time.time() - _weather_cache["at"] < CACHE_SECONDS:
        return _weather_cache["data"]
    params = {
        "latitude": lat, "longitude": lon,
        "daily": "temperature_2m_max,precipitation_probability_max",
        "temperature_unit": "fahrenheit", "timezone": "auto",
        "forecast_days": days,
    }
    try:
        resp = requests.get(WEATHER_URL, params=params, timeout=6)
        resp.raise_for_status()
        daily = resp.json()["daily"]
        data = [
            {"date": d, "high_f": hi, "rain_pct": rain or 0}
            for d, hi, rain in zip(daily["time"], daily["temperature_2m_max"],
                                   daily["precipitation_probability_max"])
        ]
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise IntegrationError("Weather forecast is unavailable right now.") from exc
    _weather_cache.update(at=time.time(), key=key, data=data)
    return data


_chatgpt_key_cache = {"key": None}


def get_chatgpt_key(config):
    """Return the ChatGPT key.

    Uses OPENAI_API_KEY if set. Otherwise exchanges the personal ASSIGNMENT_KEY
    for the ChatGPT key via the class server (GET /get_chatgpt_key, header
    x-api-key). The key is cached in memory only, never written to disk.
    """
    if config.get("OPENAI_API_KEY"):
        return config["OPENAI_API_KEY"]
    if _chatgpt_key_cache["key"]:
        return _chatgpt_key_cache["key"]
    personal_key = config.get("ASSIGNMENT_KEY")
    if not personal_key:
        raise IntegrationError(
            "AI is not configured (set ASSIGNMENT_KEY or OPENAI_API_KEY in .env).")
    url = config.get("MOTHERSHIP_URL", "").rstrip("/") + "/get_chatgpt_key"
    try:
        resp = requests.get(url, headers={"x-api-key": personal_key}, timeout=15)
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise IntegrationError("Could not reach the class key server.") from exc
    key = data.get("success") if isinstance(data, dict) else None
    if resp.status_code != 200 or not key:
        raise IntegrationError("The class key server rejected the request. "
                               "Check ASSIGNMENT_KEY in .env.")
    _chatgpt_key_cache["key"] = key
    return key


def ai_insights(config, summary, suggestions):
    """Ask the AI model for a short plain-English action plan for the owner.

    Sends only aggregated numbers (item names, waste, suggestions), never any
    customer or personal data. Returns the text, or raises IntegrationError.
    """
    api_key = get_chatgpt_key(config)

    lines = [f"Last {summary['days']} days: waste cost ${summary['waste_cost']}, "
             f"{summary['waste_units']} units wasted, revenue ${summary['revenue']}."]
    for name, e in summary["top_waste"]:
        lines.append(f"- {name}: wasted {e['waste_units']} units "
                     f"(${e['waste_cost']}, {e['waste_pct']}% of prepped)")
    lines.append("Tomorrow's suggested prep:")
    for s in suggestions:
        if s["suggested"] is not None:
            lines.append(f"- {s['name']}: {s['suggested']} ({s['reason']})")

    prompt = (
        "You are a food-cost advisor for a small restaurant owner. Using ONLY the "
        "data below, give 3 short, specific, actionable bullet points to cut waste "
        "and avoid sell-outs. No preamble, under 90 words total.\n\n" + "\n".join(lines)
    )
    base = (config.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    try:
        resp = requests.post(
            base + "/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": config["OPENAI_MODEL"],
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=30,
        )
    except requests.RequestException as exc:
        log.warning("AI call failed: %s: %s", type(exc).__name__, exc)
        raise IntegrationError("Could not reach the AI service. Try again shortly.") from exc
    if resp.status_code != 200:
        try:
            err = resp.json().get("error", {})
        except ValueError:
            err = {}
        # Log status and error code only (never the key or request details).
        log.warning("AI call failed: HTTP %s code=%s type=%s",
                    resp.status_code, err.get("code"), err.get("type"))
        raise IntegrationError("The AI service did not respond. Try again shortly.")
    try:
        text = (resp.json()["choices"][0]["message"]["content"] or "").strip()
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise IntegrationError("The AI service returned an unexpected answer.") from exc
    if not text:
        raise IntegrationError("The AI service returned an empty answer.")
    return text
