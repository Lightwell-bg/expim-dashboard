import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import db  # noqa: E402
from backend.app.main import create_app  # noqa: E402


@pytest.fixture
def db_file(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def conn(db_file):
    db.init_db(db_file)
    c = db.connect(db_file)
    yield c
    c.close()


@pytest.fixture
def client(db_file):
    # Context manager runs the lifespan (init_db) on the temp database.
    with TestClient(create_app(db_file)) as c:
        yield c
