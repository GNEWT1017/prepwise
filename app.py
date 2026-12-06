"""PrepWise: presentation + application tier routes (Flask)."""
import csv
import io
import secrets
import sqlite3
from datetime import date, timedelta

from flask import (Flask, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)

import db
import integrations
import logic
import validation as v
from config import Config


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is not set. Copy .env.example to .env and fill it in.")

    app.teardown_appcontext(db.close_db)
    with app.app_context():
        db.init_db()

    # ---------- CSRF protection ----------
    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
                abort(400, "Your session expired. Please reload the page and try again.")

    # ---------- helpers ----------
    def all_items():
        return db.get_db().execute("SELECT * FROM items ORDER BY name").fetchall()

    def log_rows():
        return [dict(r) for r in db.get_db().execute(
            """SELECT l.id, l.log_date, l.prepared, l.sold, i.name, i.unit_cost, i.sell_price
               FROM prep_logs l JOIN items i ON i.id = l.item_id
               ORDER BY l.log_date DESC""").fetchall()]

    def build_suggestions(target, forecast_day):
        out = []
        for item in all_items():
            hist = [dict(r) for r in db.get_db().execute(
                "SELECT log_date, prepared, sold FROM prep_logs WHERE item_id = ?",
                (item["id"],)).fetchall()]
            s = logic.suggest_prep(hist, target, forecast_day, item["weather_type"])
            s["name"] = item["name"]
            out.append(s)
        return out

    def tomorrow_forecast():
        """Return (forecast_list, tomorrow_dict_or_None, error_or_None)."""
        try:
            fc = integrations.get_forecast(app.config["LATITUDE"], app.config["LONGITUDE"])
        except integrations.IntegrationError as exc:
            return [], None, str(exc)
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        day = next((d for d in fc if d["date"] == tomorrow), fc[-1] if fc else None)
        return fc, day, None

    # ---------- routes ----------
    @app.route("/")
    def dashboard():
        summary = logic.summarize(log_rows(), days=7)
        forecast, tomorrow, weather_error = tomorrow_forecast()
        suggestions = build_suggestions(date.today() + timedelta(days=1), tomorrow)
        return render_template("dashboard.html", summary=summary, forecast=forecast,
                               weather_error=weather_error, suggestions=suggestions,
                               location=app.config["LOCATION_NAME"])

    @app.route("/items", methods=["GET", "POST"])
    def items():
        if request.method == "POST":
            try:
                name = v.clean_name(request.form.get("name"))
                cost = v.clean_money(request.form.get("unit_cost"), "Cost per unit")
                price = v.clean_money(request.form.get("sell_price"), "Selling price")
                wtype = v.clean_weather_type(request.form.get("weather_type", "neutral"))
                db.get_db().execute(
                    "INSERT INTO items (name, unit_cost, sell_price, weather_type) VALUES (?,?,?,?)",
                    (name, cost, price, wtype))
                db.get_db().commit()
                flash(f"Added {name}.", "success")
                return redirect(url_for("items"))
            except v.ValidationError as exc:
                flash(str(exc), "error")
            except sqlite3.IntegrityError:
                flash("An item with that name already exists.", "error")
        return render_template("items.html", items=all_items())

    @app.route("/items/<int:item_id>/edit", methods=["POST"])
    def edit_item(item_id):
        try:
            cost = v.clean_money(request.form.get("unit_cost"), "Cost per unit")
            price = v.clean_money(request.form.get("sell_price"), "Selling price")
            wtype = v.clean_weather_type(request.form.get("weather_type"))
            cur = db.get_db().execute(
                "UPDATE items SET unit_cost=?, sell_price=?, weather_type=? WHERE id=?",
                (cost, price, wtype, item_id))
            db.get_db().commit()
            if cur.rowcount == 0:
                abort(404)
            flash("Item updated.", "success")
        except v.ValidationError as exc:
            flash(str(exc), "error")
        return redirect(url_for("items"))

    @app.route("/log", methods=["GET", "POST"])
    def log():
        if request.method == "POST":
            try:
                item_id = v.clean_count(request.form.get("item_id"), "Item")
                log_date = v.clean_date(request.form.get("log_date"))
                prepared = v.clean_count(request.form.get("prepared"), "Prepared")
                sold = v.clean_count(request.form.get("sold"), "Sold")
                if sold > prepared * 3 + 50:
                    raise v.ValidationError("Sold looks far too high compared with prepared.")
                if not db.get_db().execute("SELECT 1 FROM items WHERE id=?", (item_id,)).fetchone():
                    raise v.ValidationError("That item does not exist.")
                # Upsert: logging the same item/day again updates the record.
                db.get_db().execute(
                    """INSERT INTO prep_logs (item_id, log_date, prepared, sold) VALUES (?,?,?,?)
                       ON CONFLICT(item_id, log_date)
                       DO UPDATE SET prepared=excluded.prepared, sold=excluded.sold""",
                    (item_id, log_date, prepared, sold))
                db.get_db().commit()
                w = logic.waste_units(prepared, sold)
                flash(f"Saved. Waste for that entry: {w} unit(s).", "success")
                return redirect(url_for("log"))
            except v.ValidationError as exc:
                flash(str(exc), "error")
        rows = log_rows()[:30]
        for r in rows:
            r["waste_units"] = logic.waste_units(r["prepared"], r["sold"])
            r["waste_cost"] = logic.waste_cost(r["prepared"], r["sold"], r["unit_cost"])
        return render_template("log.html", items=all_items(), rows=rows,
                               today=date.today().isoformat())

    @app.route("/log/<int:log_id>/edit", methods=["POST"])
    def edit_log(log_id):
        try:
            prepared = v.clean_count(request.form.get("prepared"), "Prepared")
            sold = v.clean_count(request.form.get("sold"), "Sold")
            cur = db.get_db().execute(
                "UPDATE prep_logs SET prepared=?, sold=? WHERE id=?", (prepared, sold, log_id))
            db.get_db().commit()
            if cur.rowcount == 0:
                abort(404)
            flash("Entry updated.", "success")
        except v.ValidationError as exc:
            flash(str(exc), "error")
        return redirect(url_for("log"))

    @app.route("/api/insights", methods=["POST"])
    def api_insights():
        """Called by JavaScript (fetch). The browser talks to Flask only;
        Flask talks to the AI service with the secret key."""
        summary = logic.summarize(log_rows(), days=7)
        if summary["entries"] == 0:
            return jsonify(ok=False, message="Log some prep data first."), 400
        _fc, tomorrow, _err = tomorrow_forecast()
        suggestions = build_suggestions(date.today() + timedelta(days=1), tomorrow)
        try:
            text = integrations.ai_insights(app.config, summary, suggestions)
            return jsonify(ok=True, insights=text)
        except integrations.IntegrationError as exc:
            return jsonify(ok=False, message=str(exc)), 502

    @app.route("/export.csv")
    def export_csv():
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["date", "item", "prepared", "sold", "waste_units", "waste_cost"])
        for r in reversed(log_rows()):
            writer.writerow([r["log_date"], r["name"], r["prepared"], r["sold"],
                             logic.waste_units(r["prepared"], r["sold"]),
                             logic.waste_cost(r["prepared"], r["sold"], r["unit_cost"])])
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=prepwise_export.csv"})

    @app.post("/demo-data")
    def demo_data():
        """Load two weeks of sample data so the app can be demoed quickly."""
        import random
        rnd = random.Random(7)
        d = db.get_db()
        samples = [("Cold Brew", 0.90, 4.50, "cold", 40), ("Latte", 1.10, 5.25, "hot", 55),
                   ("Blueberry Muffin", 0.85, 3.75, "neutral", 30),
                   ("Chicken Salad Wrap", 3.10, 9.50, "neutral", 22)]
        for name, cost, price, wt, base in samples:
            d.execute("INSERT OR IGNORE INTO items (name, unit_cost, sell_price, weather_type) VALUES (?,?,?,?)",
                      (name, cost, price, wt))
            item_id = d.execute("SELECT id FROM items WHERE name=?", (name,)).fetchone()["id"]
            for back in range(1, 15):
                day = date.today() - timedelta(days=back)
                sold = max(0, int(base * (1.25 if day.weekday() >= 5 else 1) + rnd.randint(-5, 5)))
                prepared = int(base * 1.35)
                d.execute("INSERT OR IGNORE INTO prep_logs (item_id, log_date, prepared, sold) VALUES (?,?,?,?)",
                          (item_id, day.isoformat(), prepared, min(sold, prepared)))
        d.commit()
        flash("Sample data loaded.", "success")
        return redirect(url_for("dashboard"))

    # ---------- error handling ----------
    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", code=400, message=getattr(e, "description", "Bad request.")), 400

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="That page doesn't exist."), 404

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("error.html", code=500, message="Something went wrong on our side."), 500

    @app.after_request
    def security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'")
        return resp

    return app


if __name__ == "__main__":
    create_app().run(debug=False)
