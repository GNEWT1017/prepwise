"""Server-side input validation. Every form passes through here."""
from datetime import date

WEATHER_TYPES = {"neutral", "hot", "cold"}


class ValidationError(ValueError):
    pass


def clean_name(value):
    value = (value or "").strip()
    if not 1 <= len(value) <= 60:
        raise ValidationError("Item name must be 1 to 60 characters.")
    return value


def clean_money(value, label):
    try:
        number = round(float(value), 2)
    except (TypeError, ValueError):
        raise ValidationError(f"{label} must be a number.")
    if not 0 <= number <= 10000:
        raise ValidationError(f"{label} must be between 0 and 10,000.")
    return number


def clean_count(value, label):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{label} must be a whole number.")
    if not 0 <= number <= 100000:
        raise ValidationError(f"{label} must be between 0 and 100,000.")
    return number


def clean_weather_type(value):
    if value not in WEATHER_TYPES:
        raise ValidationError("Pick a valid weather sensitivity.")
    return value


def clean_date(value):
    try:
        parsed = date.fromisoformat(value or "")
    except ValueError:
        raise ValidationError("Enter a valid date (YYYY-MM-DD).")
    if parsed > date.today():
        raise ValidationError("You can't log a future date.")
    return parsed.isoformat()
