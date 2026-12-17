"""SQLite connection helpers and database initialisation."""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from . import seed

logger = logging.getLogger(__name__)

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(path: str) -> sqlite3.Connection:
    """Open a connection in autocommit mode; services control transactions explicitly."""
    # check_same_thread=False: FastAPI runs a sync yield-dependency's setup, the endpoint
    # and the teardown in different threadpool threads; each request owns its connection
    # and uses it sequentially, so this is safe.
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db(path: str) -> None:
    """Create the schema if needed and load demo data into an empty database."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        seed.seed_if_empty(conn)
    finally:
        conn.close()
    logger.info("Database ready: %s", path)
