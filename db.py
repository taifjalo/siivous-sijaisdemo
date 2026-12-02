"""Database connection and demo initialisation."""
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from seed import seed

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_PATH = BASE_DIR / "demo.sqlite3"
TIMEZONE = ZoneInfo("Europe/Helsinki")
# Raise when schema.sql changes: older demo databases are then rebuilt automatically.
SCHEMA_VERSION = 3


def today():
    return datetime.now(TIMEZONE).date()


def connect(path=DEFAULT_PATH):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db(path=DEFAULT_PATH, day=None):
    """Recreate the tables and insert the fictional data. Returns the demo day."""
    con = connect(path)
    try:
        con.executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))
        con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        return seed(con, day or today())
    finally:
        con.close()


def schema_version(con) -> int:
    return con.execute("PRAGMA user_version").fetchone()[0]
