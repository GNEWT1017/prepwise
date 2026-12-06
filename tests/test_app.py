import re
from datetime import date, timedelta

import pytest

import integrations
import logic
from app import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE_PATH": str(tmp_path / "t.db"),
                      "OPENAI_API_KEY": "fake"})
    monkeypatch.setattr(integrations, "get_forecast",
                        lambda *a, **k: [{"date": (date.today() + timedelta(days=1)).isoformat(),
                                          "high_f": 90, "rain_pct": 10}])
    return app.test_client()


def token(client):
    html = client.get("/items").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def post(client, url, data):
    data = dict(data, csrf_token=token(client))
    return client.post(url, data=data, follow_redirects=True)


def test_pages_load(client):
    for url in ["/", "/items", "/log", "/export.csv"]:
        assert client.get(url).status_code == 200
    assert client.get("/nope").status_code == 404


def test_csrf_required(client):
    assert client.post("/items", data={"name": "x"}).status_code == 400


def test_add_item_and_validation(client):
    r = post(client, "/items", {"name": "Latte", "unit_cost": "1.1", "sell_price": "5", "weather_type": "hot"})
    assert b"Added Latte" in r.data
    assert b"already exists" in post(client, "/items", {"name": "Latte", "unit_cost": "1", "sell_price": "2"}).data
    assert b"must be a number" in post(client, "/items", {"name": "A", "unit_cost": "abc", "sell_price": "2"}).data
    assert b"between 0 and 10,000" in post(client, "/items", {"name": "B", "unit_cost": "-5", "sell_price": "2"}).data


def test_log_create_update_and_future_date(client):
    post(client, "/items", {"name": "Muffin", "unit_cost": "1", "sell_price": "3"})
    today = date.today().isoformat()
    r = post(client, "/log", {"item_id": "1", "log_date": today, "prepared": "20", "sold": "15"})
    assert b"Waste for that entry: 5" in r.data
    post(client, "/log", {"item_id": "1", "log_date": today, "prepared": "20", "sold": "18"})  # upsert
    assert b"<td data-label=\"Waste\" class=\"danger\">2" in client.get("/log").data
    fut = (date.today() + timedelta(days=2)).isoformat()
    assert b"future date" in post(client, "/log", {"item_id": "1", "log_date": fut, "prepared": "1", "sold": "1"}).data
    assert b"whole number" in post(client, "/log", {"item_id": "1", "log_date": today, "prepared": "1.5", "sold": "1"}).data


def test_csv_export(client):
    post(client, "/demo-data", {})
    r = client.get("/export.csv")
    assert r.mimetype == "text/csv" and r.data.startswith(b"date,item,prepared,sold")


def test_insights_ok_and_failure(client, monkeypatch):
    post(client, "/demo-data", {})
    t = token(client)
    monkeypatch.setattr(integrations, "ai_insights", lambda *a: "1. Prep less.")
    r = client.post("/api/insights", headers={"X-CSRF-Token": t})
    assert r.get_json()["ok"] is True

    def boom(*a):
        raise integrations.IntegrationError("AI down")
    monkeypatch.setattr(integrations, "ai_insights", boom)
    r = client.post("/api/insights", headers={"X-CSRF-Token": t})
    assert r.status_code == 502 and r.get_json()["message"] == "AI down"


def test_weather_failure_does_not_crash(client, monkeypatch):
    def boom(*a, **k):
        raise integrations.IntegrationError("Weather forecast is unavailable right now.")
    monkeypatch.setattr(integrations, "get_forecast", boom)
    post(client, "/demo-data", {})
    assert b"Weather forecast is unavailable" in client.get("/").data


def test_logic_math():
    assert logic.waste_units(10, 12) == 0
    assert logic.waste_cost(20, 15, 1.5) == 7.5
    f, _ = logic.weather_factor("cold", 90, 0)
    assert f == pytest.approx(1.2)
    f, _ = logic.weather_factor("neutral", 60, 70)
    assert f == pytest.approx(0.9)
    today = date.today()
    hist = [{"log_date": (today - timedelta(days=i)).isoformat(), "prepared": 30, "sold": 20} for i in range(1, 15)]
    s = logic.suggest_prep(hist, today + timedelta(days=1))
    assert s["baseline"] == 20 and s["suggested"] == 21  # 20 * 1.05
    assert logic.suggest_prep([], today)["suggested"] is None


def test_ai_missing_key():
    integrations._chatgpt_key_cache["key"] = None
    with pytest.raises(integrations.IntegrationError):
        integrations.ai_insights({}, {"days": 7, "waste_cost": 0, "waste_units": 0, "revenue": 0, "top_waste": []}, [])


class FakeResp:
    def __init__(self, status, data):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def test_key_exchange_success_and_header(monkeypatch):
    integrations._chatgpt_key_cache["key"] = None
    seen = {}

    def fake_get(url, headers=None, timeout=None):
        seen.update(url=url, headers=headers)
        return FakeResp(200, {"success": "chat-key"})
    monkeypatch.setattr(integrations.requests, "get", fake_get)
    cfg = {"ASSIGNMENT_KEY": "personal", "MOTHERSHIP_URL": "https://example.test"}
    assert integrations.get_chatgpt_key(cfg) == "chat-key"
    assert seen["url"] == "https://example.test/get_chatgpt_key"
    assert seen["headers"] == {"x-api-key": "personal"}
    integrations._chatgpt_key_cache["key"] = None


def test_key_exchange_rejected(monkeypatch):
    integrations._chatgpt_key_cache["key"] = None
    monkeypatch.setattr(integrations.requests, "get",
                        lambda *a, **k: FakeResp(401, {"error": "bad key"}))
    with pytest.raises(integrations.IntegrationError):
        integrations.get_chatgpt_key({"ASSIGNMENT_KEY": "x", "MOTHERSHIP_URL": "https://example.test"})


def test_direct_key_wins():
    assert integrations.get_chatgpt_key({"OPENAI_API_KEY": "direct", "ASSIGNMENT_KEY": "p"}) == "direct"


def test_ai_insights_request_shape(monkeypatch):
    integrations._chatgpt_key_cache["key"] = None
    seen = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, headers=headers, json=json)
        return FakeResp(200, {"choices": [{"message": {"content": " Tip 1 "}}]})
    monkeypatch.setattr(integrations.requests, "post", fake_post)
    cfg = {"OPENAI_API_KEY": "k", "OPENAI_MODEL": "gpt-5.4-nano"}
    summary = {"days": 7, "waste_cost": 1, "waste_units": 1, "revenue": 2,
               "top_waste": [("Latte", {"waste_units": 1, "waste_cost": 1, "waste_pct": 5})]}
    assert integrations.ai_insights(cfg, summary, []) == "Tip 1"
    assert seen["url"] == "https://api.openai.com/v1/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer k"
    assert seen["json"]["model"] == "gpt-5.4-nano"


def test_ai_insights_http_error(monkeypatch):
    monkeypatch.setattr(integrations.requests, "post",
                        lambda *a, **k: FakeResp(401, {"error": {"code": "invalid_api_key"}}))
    with pytest.raises(integrations.IntegrationError):
        integrations.ai_insights({"OPENAI_API_KEY": "k", "OPENAI_MODEL": "m"},
                                 {"days": 7, "waste_cost": 0, "waste_units": 0, "revenue": 0, "top_waste": []}, [])
