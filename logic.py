"""Application tier, business logic: waste math, prep suggestions, weather rules.

Pure functions (no Flask, no database) so they are easy to explain and test.
"""
import math
from datetime import date, timedelta

SAFETY_BUFFER = 0.05      # always prep 5% above the forecast
SELLOUT_BUFFER = 0.10     # prep 10% extra if the item sold out recently
MIN_SAME_DAY_SAMPLES = 2  # need 2+ same-weekday records to trust that pattern


def waste_units(prepared, sold):
    """Units thrown away. Selling more than prepared means zero waste."""
    return max(0, prepared - sold)


def waste_cost(prepared, sold, unit_cost):
    return round(waste_units(prepared, sold) * unit_cost, 2)


def sold_out(prepared, sold):
    """Selling every unit prepared hints that we may have lost sales."""
    return prepared > 0 and sold >= prepared


def weather_factor(weather_type, high_f, rain_pct):
    """Return (multiplier, reason) for demand given the forecast.

    Rules (simple on purpose, so the owner can understand them):
      * cold day (<= 45F): hot drinks/food sell more (+15%)
      * hot day (>= 85F): cold items +20%, hot items -10%
      * likely rain (>= 60%): walk-in traffic drops (-10%)
    """
    factor, reasons = 1.0, []
    if high_f is not None:
        if high_f <= 45 and weather_type == "hot":
            factor *= 1.15
            reasons.append(f"cold day ({high_f:.0f}F) boosts hot items")
        elif high_f >= 85 and weather_type == "cold":
            factor *= 1.20
            reasons.append(f"hot day ({high_f:.0f}F) boosts cold items")
        elif high_f >= 85 and weather_type == "hot":
            factor *= 0.90
            reasons.append(f"hot day ({high_f:.0f}F) slows hot items")
    if rain_pct is not None and rain_pct >= 60:
        factor *= 0.90
        reasons.append(f"{rain_pct:.0f}% chance of rain lowers foot traffic")
    return factor, "; ".join(reasons) or "no weather adjustment"


def suggest_prep(history, target_date, weather=None, weather_type="neutral"):
    """Recommend how many units to prepare for `target_date`.

    history: list of dicts with log_date (ISO str), prepared, sold; any order.
    Returns dict: suggested, baseline, basis, reason, confidence.
    """
    if not history:
        return {"suggested": None, "baseline": None, "basis": "no data",
                "reason": "Log a few days of prep to unlock suggestions.",
                "confidence": "none"}

    rows = sorted(history, key=lambda r: r["log_date"], reverse=True)
    weekday = target_date.weekday()
    same_day = [r for r in rows
                if date.fromisoformat(r["log_date"]).weekday() == weekday][:4]

    if len(same_day) >= MIN_SAME_DAY_SAMPLES:
        sample, basis = same_day, f"average of last {len(same_day)} same weekdays"
    else:
        sample, basis = rows[:7], f"average of last {min(7, len(rows))} days"

    baseline = sum(r["sold"] for r in sample) / len(sample)

    buffer = SAFETY_BUFFER
    if any(sold_out(r["prepared"], r["sold"]) for r in rows[:3]):
        buffer = SELLOUT_BUFFER
        basis += " + extra buffer (sold out recently)"

    reason = "no weather adjustment"
    factor = 1.0
    if weather:
        factor, reason = weather_factor(
            weather_type, weather.get("high_f"), weather.get("rain_pct"))

    suggested = max(0, math.ceil(baseline * factor * (1 + buffer)))
    confidence = "high" if len(sample) >= 4 else "medium" if len(sample) >= 2 else "low"
    return {"suggested": suggested, "baseline": round(baseline, 1),
            "basis": basis, "reason": reason, "confidence": confidence}


def summarize(rows, days=7, today=None):
    """Roll up logs from the last `days` days into totals for the dashboard.

    rows: dicts with log_date, prepared, sold, unit_cost, sell_price, name.
    """
    today = today or date.today()
    cutoff = (today - timedelta(days=days - 1)).isoformat()
    recent = [r for r in rows if r["log_date"] >= cutoff]

    total_waste_cost = 0.0
    total_waste_units = 0
    revenue = 0.0
    per_item = {}
    for r in recent:
        w_units = waste_units(r["prepared"], r["sold"])
        w_cost = w_units * r["unit_cost"]
        total_waste_units += w_units
        total_waste_cost += w_cost
        revenue += r["sold"] * r["sell_price"]
        entry = per_item.setdefault(r["name"], {"waste_cost": 0.0, "waste_units": 0,
                                                "prepared": 0, "sold": 0})
        entry["waste_cost"] += w_cost
        entry["waste_units"] += w_units
        entry["prepared"] += r["prepared"]
        entry["sold"] += r["sold"]

    ranked = sorted(per_item.items(), key=lambda kv: kv[1]["waste_cost"], reverse=True)
    for _name, e in ranked:
        e["waste_cost"] = round(e["waste_cost"], 2)
        e["waste_pct"] = round(100 * e["waste_units"] / e["prepared"], 1) if e["prepared"] else 0.0
    return {
        "days": days,
        "entries": len(recent),
        "waste_cost": round(total_waste_cost, 2),
        "waste_units": total_waste_units,
        "revenue": round(revenue, 2),
        "top_waste": ranked[:5],
    }
