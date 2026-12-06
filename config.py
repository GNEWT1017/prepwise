"""Configuration: every secret and setting comes from environment variables."""
import os
from dotenv import load_dotenv

load_dotenv()  # reads a local .env file if present (it is git-ignored)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-5.4-nano")
    OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL") or None
    # Class setup: your personal key (from the genkey page) is exchanged for the
    # ChatGPT key by the instructor's server. Leave OPENAI_API_KEY blank to use it.
    ASSIGNMENT_KEY = os.environ.get("ASSIGNMENT_KEY")
    MOTHERSHIP_URL = os.environ.get(
        "MOTHERSHIP_URL",
        "https://mothership-crg7hzedd6ckfegv.eastus-01.azurewebsites.net")
    DATABASE_PATH = os.environ.get("DATABASE_PATH", "prepwise.db")
    LOCATION_NAME = os.environ.get("LOCATION_NAME", "Minneapolis, MN")
    LATITUDE = float(os.environ.get("LATITUDE", "44.9778"))
    LONGITUDE = float(os.environ.get("LONGITUDE", "-93.2650"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
