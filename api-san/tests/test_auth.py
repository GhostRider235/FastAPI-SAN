import pytest

from app import passwords
from app.controllers import auth_controller
from app.models import usuario_model

REG = {"nombre": "Ana Pérez", "email": "Ana@Correo.com", "password": "clave-segura-1"}
ADMIN_URL = "/api/dashboard/admin/resumen"


@pytest.fixture(autouse=True)
def limpio(client):
    auth_controller.limpiar_intentos()


def test_hash_y_verificacion():
    h = passwords.hashear("secreta123")
    assert h != "secreta123" and h.startswith("scrypt$")
    assert passwords.verificar("secreta123", h)
    assert not passwords.verificar("otra", h)
    assert not passwords.verificar("x", "basura")
    assert passwords.hashear("secreta123") != h  # sal distinta


def test_registro_devuelve_token_y_no_guarda_texto_plano(anonimo):
    r = anonimo.post("/api/auth/register", json=REG)
    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["token_type"] == "bearer" and cuerpo["usuario"]["rol"] == "VOLUNTARIO"
    assert cuerpo["usuario"]["email"] == "ana@correo.com"
    assert "passwordHash" not in str(cuerpo)
    guardado = usuario_model.buscar_por_email("ana@correo.com")
    assert guardado["passwordHash"] != REG["password"]


def test_registro_no_permite_elegir_rol(anonimo):
    r = anonimo.post("/api/auth/register", json={**REG, "rol": "ADMIN", "fundacionId": "x"})
    assert r.status_code == 201 and r.json()["usuario"]["rol"] == "VOLUNTARIO"
    t = r.json()["access_token"]
    assert anonimo.get(ADMIN_URL, headers={"Authorization": f"Bearer {t}"}).status_code == 403


def test_registro_duplicado_409(anonimo):
    anonimo.post("/api/auth/register", json=REG)
    assert anonimo.post("/api/auth/register", json={**REG, "email": "ANA@correo.com"}).status_code == 409


@pytest.mark.parametrize("cambio", [{"password": "corta"}, {"email": "no-es-correo"}, {"nombre": "A"}])
def test_registro_valida_datos(anonimo, cambio):
    assert anonimo.post("/api/auth/register", json={**REG, **cambio}).status_code == 422


def test_login_ok_y_token_sirve(anonimo):
    anonimo.post("/api/auth/register", json=REG)
    r = anonimo.post("/api/auth/login", json={"email": "ana@correo.com", "password": REG["password"]})
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    yo = anonimo.get("/api/auth/me", headers=h)
    assert yo.status_code == 200 and yo.json()["email"] == "ana@correo.com"
    uid = yo.json()["id"]
    assert anonimo.get(f"/api/dashboard/voluntario/{uid}/resumen", headers=h).status_code == 200
    assert anonimo.get("/api/dashboard/voluntario/otro/resumen", headers=h).status_code == 403


def test_login_fallido_mensaje_generico(anonimo):
    anonimo.post("/api/auth/register", json=REG)
    mala = anonimo.post("/api/auth/login", json={"email": "ana@correo.com", "password": "incorrecta1"})
    inexistente = anonimo.post("/api/auth/login", json={"email": "no@existe.com", "password": "incorrecta1"})
    assert mala.status_code == inexistente.status_code == 401
    assert mala.json() == inexistente.json()


def test_login_bloqueo_por_intentos(anonimo):
    anonimo.post("/api/auth/register", json=REG)
    mal = {"email": "ana@correo.com", "password": "incorrecta1"}
    for _ in range(5):
        assert anonimo.post("/api/auth/login", json=mal).status_code == 401
    assert anonimo.post("/api/auth/login", json=mal).status_code == 429
    # aun con la clave correcta sigue bloqueado durante la ventana
    assert anonimo.post("/api/auth/login", json={**mal, "password": REG["password"]}).status_code == 429


def test_usuario_de_spring_sin_password_no_entra(anonimo):
    usuario_model.usuarios.insert_one({"nombre": "Luis", "email": "luis@correo.com"})
    r = anonimo.post("/api/auth/login", json={"email": "luis@correo.com", "password": "cualquiera1"})
    assert r.status_code == 401


def test_me_requiere_token(anonimo):
    assert anonimo.get("/api/auth/me").status_code == 401
