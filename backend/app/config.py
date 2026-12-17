"""Application settings: config.ini with an APP_DB_PATH environment override."""
from __future__ import annotations

import configparser
import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config.ini"


@dataclass(frozen=True)
class Settings:
    db_path: str
    host: str
    port: int


def resolve_path(value: str) -> str:
    """Relative paths are resolved against the project root, not the cwd."""
    p = Path(value)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return str(p)


def load_settings() -> Settings:
    parser = configparser.ConfigParser()
    parser.read(CONFIG_PATH, encoding="utf-8")
    section = parser["app"] if parser.has_section("app") else {}
    db_path = os.environ.get("APP_DB_PATH") or section.get("db_path", "data/app.db")
    return Settings(
        db_path=resolve_path(db_path),
        host=section.get("host", "127.0.0.1"),
        port=int(section.get("port", "8000")),
    )
