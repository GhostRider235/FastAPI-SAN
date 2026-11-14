import sys
from pathlib import Path
from unittest.mock import patch

import mongomock
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with patch("pymongo.MongoClient", mongomock.MongoClient):
    from app.config import database
    from main import app


@pytest.fixture
def client():
    for nombre in database.db.list_collection_names():
        database.db[nombre].delete_many({})
    return TestClient(app)
