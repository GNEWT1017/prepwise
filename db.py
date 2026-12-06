"""Data tier: SQLite connection handling and schema."""
import sqlite3
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    unit_cost REAL NOT NULL CHECK (unit_cost >= 0),
    sell_price REAL NOT NULL CHECK (sell_price >= 0),
    weather_type TEXT NOT NULL DEFAULT 'neutral'
);
CREATE TABLE IF NOT EXISTS prep_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    log_date TEXT NOT NULL,
    prepared INTEGER NOT NULL CHECK (prepared >= 0),
    sold INTEGER NOT NULL CHECK (sold >= 0),
    UNIQUE (item_id, log_date)
);
"""


def get_db():
    """One connection per request, stored on Flask's `g` object."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE_PATH"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()
