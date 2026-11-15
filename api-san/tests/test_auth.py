import bcrypt
import jwt
import pytest

from app import passwords
from app.controllers import auth_controller
from app.models import fundacion_model, usuario_model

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


# --- Cuentas del backend Spring Boot (contraseña BCrypt `$2a$...` en `contrasena`) ---


def _bcrypt_java(clave):
    """Hash con el mismo formato que genera BCryptPasswordEncoder de Spring ($2a$)."""
    return bcrypt.hashpw(clave.encode()[:72], bcrypt.gensalt(rounds=4, prefix=b"2a")).decode()


def _login(anonimo, email, password):
    return anonimo.post("/api/auth/login", json={"email": email, "password": password})


def _claims(respuesta):
    return jwt.decode(respuesta.json()["access_token"], options={"verify_signature": False})


def test_bcrypt_formato_java():
    h = _bcrypt_java("Clave-Spring-1")
    assert h.startswith("$2a$") and len(h) == 60
    assert passwords.verificar_bcrypt("Clave-Spring-1", h)
    assert not passwords.verificar_bcrypt("otra", h)
    assert not passwords.verificar_bcrypt("x", "no-es-un-hash")
    # BCrypt solo usa los primeros 72 bytes (igual que Java): no debe lanzar error
    larga = "a" * 80
    assert passwords.verificar_bcrypt(larga, _bcrypt_java(larga))


def test_usuario_de_spring_entra_con_su_bcrypt(anonimo):
    usuario_model.usuarios.insert_one(
        {"nombre": "Luis Spring", "email": "Luis@Correo.com", "contrasena": _bcrypt_java("Clave-Spring-1"), "rol": "USER"}
    )
    # el correo se compara sin distinguir mayúsculas
    r = _login(anonimo, "LUIS@correo.com", "Clave-Spring-1")
    assert r.status_code == 200
    usuario = r.json()["usuario"]
    assert usuario["rol"] == "VOLUNTARIO"  # USER (Spring) -> VOLUNTARIO
    assert _claims(r)["rol"] == "VOLUNTARIO" and _claims(r)["sub"] == usuario["id"]
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert anonimo.get("/api/auth/me", headers=h).json()["email"] == "Luis@Correo.com"
    assert anonimo.get(f"/api/dashboard/voluntario/{usuario['id']}/resumen", headers=h).status_code == 200
    assert anonimo.get(ADMIN_URL, headers=h).status_code == 403


def test_usuario_de_spring_clave_incorrecta(anonimo):
    usuario_model.usuarios.insert_one({"nombre": "Luis", "email": "luis@correo.com", "contrasena": _bcrypt_java("Clave-Spring-1")})
    r = _login(anonimo, "luis@correo.com", "Clave-Equivocada1")
    assert r.status_code == 401 and r.json() == _login(anonimo, "no@existe.com", "Clave-Equivocada1").json()


def test_admin_de_spring_recibe_rol_admin(anonimo):
    usuario_model.usuarios.insert_one({"nombre": "Root", "email": "root@correo.com", "contrasena": _bcrypt_java("Clave-Admin-1"), "rol": "ADMIN"})
    r = _login(anonimo, "root@correo.com", "Clave-Admin-1")
    assert r.status_code == 200 and _claims(r)["rol"] == "ADMIN"
    assert anonimo.get(ADMIN_URL, headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 200


def test_rol_desconocido_o_ausente_nunca_es_admin(anonimo):
    for i, rol in enumerate(["SUPERUSER", "administrator", None]):
        doc = {"nombre": f"U{i}", "email": f"u{i}@correo.com", "contrasena": _bcrypt_java("Clave-1234")}
        if rol:
            doc["rol"] = rol
        usuario_model.usuarios.insert_one(doc)
        r = _login(anonimo, f"u{i}@correo.com", "Clave-1234")
        assert r.status_code == 200 and _claims(r)["rol"] == "VOLUNTARIO"
        assert anonimo.get(ADMIN_URL, headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 403


def test_contrasena_en_texto_plano_se_rechaza(anonimo):
    # Los datos generados guardan la clave sin cifrar: no se acepta ese formato.
    usuario_model.usuarios.insert_one({"nombre": "Mock", "email": "mock@correo.com", "contrasena": "Zx9#kQ2!pLm4"})
    assert _login(anonimo, "mock@correo.com", "Zx9#kQ2!pLm4").status_code == 401


def test_password_hash_tiene_prioridad_sobre_contrasena(anonimo):
    usuario_model.usuarios.insert_one(
        {
            "nombre": "Ambos",
            "email": "ambos@correo.com",
            "contrasena": _bcrypt_java("clave-vieja-1"),
            "passwordHash": passwords.hashear("clave-nueva-1"),
        }
    )
    assert _login(anonimo, "ambos@correo.com", "clave-vieja-1").status_code == 401
    assert _login(anonimo, "ambos@correo.com", "clave-nueva-1").status_code == 200


def test_login_no_modifica_el_documento_de_spring(anonimo):
    usuario_model.usuarios.insert_one({"nombre": "Luis", "email": "luis@correo.com", "contrasena": _bcrypt_java("Clave-Spring-1"), "rol": "USER"})
    antes = dict(usuario_model.buscar_por_email("luis@correo.com"))
    assert _login(anonimo, "luis@correo.com", "Clave-Spring-1").status_code == 200
    assert dict(usuario_model.buscar_por_email("luis@correo.com")) == antes  # sin passwordHash ni otros cambios


def test_fundacion_de_spring_entra_por_correo(anonimo):
    fid = fundacion_model.fundaciones.insert_one(
        {"nombre": "Manos Unidas", "correo": "Fund@San.com", "contrasena": _bcrypt_java("Clave-Fund-1"), "estado": "APROBADA", "rol": "FUNDACION"}
    ).inserted_id
    r = _login(anonimo, "fund@san.com", "Clave-Fund-1")
    assert r.status_code == 200
    usuario = r.json()["usuario"]
    assert usuario["rol"] == "FUNDACION" and usuario["fundacionId"] == str(fid) and usuario["nombre"] == "Manos Unidas"
    assert _claims(r)["fundacionId"] == str(fid)
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert anonimo.get("/api/auth/me", headers=h).json()["id"] == str(fid)
    assert anonimo.get(f"/api/dashboard/fundacion/{fid}/resumen", headers=h).status_code == 200
    assert anonimo.get("/api/dashboard/fundacion/otra/resumen", headers=h).status_code == 403
    assert anonimo.get(ADMIN_URL, headers=h).status_code == 403


def test_fundacion_no_aprobada_no_entra(anonimo):
    fundacion_model.fundaciones.insert_one(
        {"nombre": "Nueva", "correo": "nueva@san.com", "contrasena": _bcrypt_java("Clave-Fund-1"), "estado": "PENDIENTE"}
    )
    # con la clave correcta se informa el motivo; con una incorrecta no se revela nada
    assert _login(anonimo, "nueva@san.com", "Clave-Fund-1").status_code == 403
    assert _login(anonimo, "nueva@san.com", "Equivocada-1").status_code == 401


def test_usuario_tiene_prioridad_sobre_fundacion_con_el_mismo_correo(anonimo):
    usuario_model.usuarios.insert_one({"nombre": "U", "email": "mismo@san.com", "contrasena": _bcrypt_java("clave-usuario-1")})
    fundacion_model.fundaciones.insert_one(
        {"nombre": "F", "correo": "mismo@san.com", "contrasena": _bcrypt_java("clave-fund-1"), "estado": "APROBADA"}
    )
    assert _claims(_login(anonimo, "mismo@san.com", "clave-usuario-1"))["rol"] == "VOLUNTARIO"
    assert _login(anonimo, "mismo@san.com", "clave-fund-1").status_code == 401
