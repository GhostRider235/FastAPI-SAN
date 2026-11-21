import pytest

from app.config import database as db
from app.controllers import auth_controller

DATOS = {
    "nombre": "Fundación Manos Unidas",
    "correo": "Contacto@ManosUnidas.org",
    "password": "una-clave-segura",
    "descripcion": "Apoyamos a niños con refuerzo escolar.",
    "contacto": "3001234567",
    "ubicacion": "Cartagena, Bolívar",
}


@pytest.fixture(autouse=True)
def _estado_limpio():
    for nombre in db.db.list_collection_names():
        db.db[nombre].delete_many({})
    auth_controller.limpiar_intentos()


def _login(client, correo, password):
    return client.post("/api/auth/login", json={"email": correo, "password": password})


def test_registro_crea_la_fundacion_pendiente_y_sin_token(anonimo):
    r = anonimo.post("/api/auth/register-fundacion", json=DATOS)
    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["estado"] == "PENDIENTE" and cuerpo["nombre"] == "Fundación Manos Unidas"
    assert "access_token" not in cuerpo and "token" not in cuerpo  # no hay sesión hasta que la aprueben
    f = db.fundaciones.find_one({"correo": "contacto@manosunidas.org"})  # el correo se guarda en minúsculas
    assert f["estado"] == "PENDIENTE" and f["fondos"] == "0" and f["cantidadVoluntarios"] == 0
    assert (f["descripcion"], f["contacto"], f["ubicacion"]) == (DATOS["descripcion"], DATOS["contacto"], DATOS["ubicacion"])
    # la contraseña se guarda con hash, nunca en claro
    assert f["passwordHash"].startswith("scrypt$") and DATOS["password"] not in str(f)


def test_no_puede_iniciar_sesion_hasta_que_el_admin_la_apruebe(client, anonimo):
    fid = anonimo.post("/api/auth/register-fundacion", json=DATOS).json()["id"]
    r = _login(anonimo, "contacto@manosunidas.org", DATOS["password"])
    assert r.status_code == 403 and "no ha sido aprobada" in r.json()["detail"]
    assert _login(anonimo, "contacto@manosunidas.org", "otra-clave-1").status_code == 401  # clave mala sigue siendo 401

    assert client.put(f"/api/admin/fundaciones/{fid}/estado", json={"estado": "APROBADA"}).status_code == 200
    ok = _login(anonimo, "CONTACTO@manosunidas.org", DATOS["password"])
    assert ok.status_code == 200
    usuario = ok.json()["usuario"]
    assert usuario["rol"] == "FUNDACION" and usuario["fundacionId"] == fid
    assert ok.json()["access_token"]


def test_aparece_para_el_admin_como_pendiente(client, anonimo):
    anonimo.post("/api/auth/register-fundacion", json=DATOS)
    lista = client.get("/api/admin/fundaciones").json()
    mia = next(f for f in lista if f["nombre"] == "Fundación Manos Unidas")
    assert mia["estado"] == "PENDIENTE" and mia["correo"] == "contacto@manosunidas.org"


def test_correo_repetido_entre_fundaciones_y_usuarios(anonimo):
    assert anonimo.post("/api/auth/register-fundacion", json=DATOS).status_code == 201
    assert anonimo.post("/api/auth/register-fundacion", json={**DATOS, "correo": "contacto@manosunidas.org"}).status_code == 409
    # un voluntario ya registrado con ese correo bloquea a la fundación...
    anonimo.post("/api/auth/register", json={"nombre": "Ana", "email": "ana@correo.com", "password": "clave-larga-1"})
    assert anonimo.post("/api/auth/register-fundacion", json={**DATOS, "correo": "ana@correo.com"}).status_code == 409
    # ...y una fundación ya registrada bloquea a un voluntario
    assert anonimo.post("/api/auth/register",
                        json={"nombre": "Otra", "email": "contacto@manosunidas.org", "password": "clave-larga-1"}).status_code == 409


@pytest.mark.parametrize("campo,valor", [
    ("nombre", "A"),
    ("correo", "no-es-un-correo"),
    ("password", "corta"),
    ("descripcion", "muy corta"),
    ("contacto", "12"),
    ("ubicacion", "X"),
])
def test_valida_cada_campo(anonimo, campo, valor):
    assert anonimo.post("/api/auth/register-fundacion", json={**DATOS, campo: valor}).status_code == 422
    assert db.fundaciones.count_documents({}) == 0


def test_faltan_campos(anonimo):
    sin = {k: v for k, v in DATOS.items() if k != "contacto"}
    assert anonimo.post("/api/auth/register-fundacion", json=sin).status_code == 422
