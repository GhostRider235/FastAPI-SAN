from datetime import datetime

import pytest
from bson import ObjectId

from app.config import comprobantes
from app.config import database as db
from tests.conftest import token


def _como(rol, uid):
    return {"Authorization": f"Bearer {token(rol, uid)}"}


def test_mis_recargas_solo_trae_las_del_usuario_y_las_nuevas_primero(client):
    ana, luis = str(ObjectId()), str(ObjectId())
    db.recargas.insert_many([
        {"usuarioId": ana, "monto": "50000", "descripcion": "Nequi", "fecha": datetime(2026, 10, 5),
         "estado": "aprobada", "comprobantePdf": "a.pdf"},
        {"usuarioId": ana, "monto": 20000, "descripcion": "", "fecha": datetime(2026, 11, 1), "estado": "PENDIENTE"},
        {"usuarioId": luis, "monto": "999", "fecha": datetime(2026, 11, 2), "estado": "APROBADA"},
    ])
    datos = client.get("/api/recargas/mias", headers=_como("VOLUNTARIO", ana)).json()
    assert [r["monto"] for r in datos] == [20000, 50000]  # solo las suyas, la más nueva primero
    assert datos[0]["estado"] == "PENDIENTE" and datos[0]["descripcion"] is None
    assert datos[1]["estado"] == "APROBADA" and datos[1]["comprobante"] is True
    assert datos[1]["fecha"] == "2026-10-05" and datos[1]["descripcion"] == "Nequi"
    assert "usuarioId" not in datos[0] and "email" not in datos[0]


def test_mis_recargas_sin_recargas_y_sin_token(client, anonimo):
    assert client.get("/api/recargas/mias", headers=_como("VOLUNTARIO", str(ObjectId()))).json() == []
    assert anonimo.get("/api/recargas/mias").status_code == 401


# ---- Crear una recarga con comprobante ----
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setattr(comprobantes, "CARPETA", tmp_path / "comprobantes")
    return tmp_path / "comprobantes"


def _voluntario():
    uid = str(db.usuarios.insert_one({"nombre": "Eva"}).inserted_id)
    return uid, _como("VOLUNTARIO", uid)


def _enviar(client, headers, archivo=("c.png", PNG), **campos):
    datos = {"monto": "50000", "tipoPago": "nequi", **campos}
    datos = {k: v for k, v in datos.items() if v is not None}
    archivos = {"comprobante": archivo} if archivo else None
    return client.post("/api/recargas", data=datos, files=archivos, headers=headers)


def test_crear_recarga_con_imagen_queda_pendiente_y_guarda_el_archivo(client, carpeta):
    uid, h = _voluntario()
    r = _enviar(client, h, archivo=("../../mi foto.png", PNG), descripcion="  Pago de octubre ")
    assert r.status_code == 201
    datos = r.json()
    assert datos["monto"] == 50000 and datos["estado"] == "PENDIENTE" and datos["tipoPago"] == "NEQUI"
    assert datos["comprobante"] is True and datos["descripcion"] == "Pago de octubre"
    guardada = db.recargas.find_one({"usuarioId": uid})
    assert guardada["comprobantePdf"].endswith(".png") and "/" not in guardada["comprobantePdf"]
    assert [f.name for f in carpeta.iterdir()] == [guardada["comprobantePdf"]]  # nada fuera de la carpeta
    assert (carpeta / guardada["comprobantePdf"]).read_bytes() == PNG
    # y aparece en "mis recargas" y en la lista del admin
    assert client.get("/api/recargas/mias", headers=h).json()[0]["id"] == datos["id"]
    assert client.get("/api/admin/recargas").json()[0]["tipoPago"] == "NEQUI"


def test_crear_recarga_acepta_pdf_y_jpg_por_su_contenido(client, carpeta):
    _, h = _voluntario()
    assert _enviar(client, h, archivo=("factura.pdf", PDF)).status_code == 201
    # el nombre miente (.pdf) pero es un JPG: se guarda como jpg
    assert _enviar(client, h, archivo=("x.pdf", b"\xff\xd8\xff\xe0" + b"0" * 20)).status_code == 201
    assert sorted(f.suffix for f in carpeta.iterdir()) == [".jpg", ".pdf"]


def test_crear_recarga_rechaza_archivos_y_datos_invalidos(client, carpeta, monkeypatch):
    _, h = _voluntario()
    assert _enviar(client, h, archivo=("virus.pdf", b"MZ no es un pdf")).status_code == 422  # contenido falso
    assert _enviar(client, h, archivo=("vacio.pdf", b"")).status_code == 422
    assert _enviar(client, h, archivo=None).status_code == 422  # falta el comprobante
    assert _enviar(client, h, monto="0").status_code == 422
    assert _enviar(client, h, monto="-5").status_code == 422
    assert _enviar(client, h, monto="999999999").status_code == 422
    assert _enviar(client, h, monto="abc").status_code == 422
    assert _enviar(client, h, monto=None).status_code == 422
    assert _enviar(client, h, tipoPago="bitcoin").status_code == 422
    monkeypatch.setattr(comprobantes, "MAX_BYTES", 32)
    assert _enviar(client, h, archivo=("grande.png", PNG)).status_code == 413
    assert db.recargas.count_documents({}) == 0 and not carpeta.exists()  # nada se guardó


def test_crear_recarga_exige_voluntario_con_sesion(client, anonimo, carpeta):
    assert _enviar(anonimo, {}).status_code == 401
    assert _enviar(client, _como("ADMIN", "admin-1")).status_code == 403
    assert _enviar(client, _como("VOLUNTARIO", str(ObjectId()))).status_code == 404  # usuario que no existe
    assert db.recargas.count_documents({}) == 0
