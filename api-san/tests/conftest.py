import os
import sys
from pathlib import Path
from unittest.mock import patch

import mongomock
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ["JWT_SECRET"] = "secreto-de-pruebas-con-longitud-suficiente"
os.environ.pop("JWT_ISSUER", None)

with patch("pymongo.MongoClient", mongomock.MongoClient):
    from app.config import database
    from main import app


def token(rol, sub="admin-1", fundacion=None, **extra):
    from scripts.generar_token import generar

    return generar(sub, rol, fundacion)


@pytest.fixture
def client():
    for nombre in database.db.list_collection_names():
        database.db[nombre].delete_many({})
    cliente = TestClient(app)
    cliente.headers["Authorization"] = f"Bearer {token('ADMIN')}"
    return cliente


@pytest.fixture
def anonimo():
    return TestClient(app)
