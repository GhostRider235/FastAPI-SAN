"""Lista de voluntarios de una fundación y acciones de aceptar / rechazar,
más el vocabulario de Spring Boot (ACTIVO / Aprobado) en los dashboards."""

from datetime import datetime

import pytest
from bson import ObjectId

from app.config import database as db
from tests.conftest import token


def con(rol, sub="u1", fundacion=None):
    return {"Authorization": f"Bearer {token(rol, sub, fundacion)}"}


@pytest.fixture
def escenario(client):  # `client` limpia la base antes de cada prueba
    """Dos fundaciones; la primera con 4 participaciones de distinto estado."""
    f1, f2 = ObjectId(), ObjectId()
    db.fundaciones.insert_many([
        {"_id": f1, "nombre": "Manos Unidas", "estado": "APROBADA", "cantidadVoluntarios": 1},
        {"_id": f2, "nombre": "Otra", "estado": "APROBADA", "cantidadVoluntarios": 0},
    ])
    proyecto = ObjectId()
    db.proyectos.insert_one({"_id": proyecto, "nombre": "Biblioteca", "fundacionId": str(f1), "estado": "ACTIVO"})
    ana, beto, carla, dario = ObjectId(), ObjectId(), ObjectId(), ObjectId()
    db.usuarios.insert_many([
        {"_id": ana, "nombre": "Ana Ruiz", "email": "ana@x.com", "telefono": "300"},
        {"_id": beto, "nombre": "Beto Sol", "email": "beto@x.com"},
        {"_id": carla, "nombre": "Carla Paz", "email": "carla@x.com"},
        {"_id": dario, "nombre": "Darío Luna", "email": "dario@x.com"},
    ])
    ids = {}
    for clave, usuario, estado in [("ana", ana, "ACTIVO"), ("beto", beto, "PENDIENTE"),
                                   ("carla", carla, "RECHAZADO"), ("dario", dario, "Aprobado")]:
        ids[clave] = db.voluntarios.insert_one({
            "usuarioId": str(usuario), "proyectoId": str(proyecto), "fundacionId": str(f1),
            "estado": estado, "fechaAsignacion": datetime(2026, 5, 3),
        }).inserted_id
    # una participación de otra fundación
    ajeno = db.voluntarios.insert_one({
        "usuarioId": str(ana), "proyectoId": str(proyecto), "fundacionId": str(f2), "estado": "PENDIENTE",
    }).inserted_id
    return {"f1": str(f1), "f2": str(f2), "ids": {k: str(v) for k, v in ids.items()}, "ajeno": str(ajeno)}


def contador(fundacion_id):
    return db.fundaciones.find_one({"_id": ObjectId(fundacion_id)})["cantidadVoluntarios"]


def test_lista_con_nombres_y_pendientes_primero(client, escenario):
    r = client.get(f"/api/dashboard/fundacion/{escenario['f1']}/voluntarios")
    assert r.status_code == 200
    filas = r.json()
    assert [f["nombre"] for f in filas] == ["Beto Sol", "Ana Ruiz", "Darío Luna", "Carla Paz"]
    assert [f["estado"] for f in filas] == ["PENDIENTE", "ACTIVO", "ACTIVO", "RECHAZADO"]  # Aprobado -> ACTIVO
    ana = filas[1]
    assert ana["email"] == "ana@x.com" and ana["telefono"] == "300"
    assert ana["proyecto"] == "Biblioteca" and ana["fecha"] == "2026-05-03"
    assert "ajeno" not in str(filas) and len(filas) == 4  # solo los de esta fundación


def test_usa_datos_copiados_si_el_usuario_no_existe(client, escenario):
    db.voluntarios.insert_one({
        "usuarioId": "no-existe", "proyectoId": "no-existe", "fundacionId": escenario["f1"], "estado": "PAUSADO",
        "nombreUsuario": "Eva Copia", "correoUsuario": "eva@x.com", "nombreProyecto": "Taller",
    })
    filas = client.get(f"/api/dashboard/fundacion/{escenario['f1']}/voluntarios").json()
    eva = next(f for f in filas if f["nombre"] == "Eva Copia")
    assert eva["email"] == "eva@x.com" and eva["proyecto"] == "Taller" and eva["estado"] == "PAUSADO"


def test_aceptar_cambia_estado_y_cuenta(client, escenario):
    r = client.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['beto']}/aceptar")
    assert r.status_code == 200 and r.json()["estado"] == "ACTIVO" and r.json()["nombre"] == "Beto Sol"
    assert db.voluntarios.find_one({"_id": ObjectId(escenario["ids"]["beto"])})["estado"] == "ACTIVO"
    assert contador(escenario["f1"]) == 2  # PENDIENTE -> ACTIVO suma 1 (como Spring)


def test_repetir_la_accion_no_duplica(client, escenario):
    url = f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['beto']}/aceptar"
    assert client.put(url).status_code == 200
    assert client.put(url).status_code == 200  # doble toque
    assert contador(escenario["f1"]) == 2


def test_rechazar_a_un_activo_resta(client, escenario):
    r = client.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['ana']}/rechazar")
    assert r.json()["estado"] == "RECHAZADO" and contador(escenario["f1"]) == 0


def test_rechazar_a_un_pendiente_no_cambia_el_contador(client, escenario):
    client.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['beto']}/rechazar")
    assert contador(escenario["f1"]) == 1


def test_el_contador_nunca_es_negativo(client, escenario):
    db.fundaciones.update_one({"_id": ObjectId(escenario["f1"])}, {"$set": {"cantidadVoluntarios": 0}})
    client.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['ana']}/rechazar")
    assert contador(escenario["f1"]) == 0


def test_aceptar_a_uno_rechazado_lo_reactiva(client, escenario):
    client.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['carla']}/aceptar")
    assert contador(escenario["f1"]) == 2


def test_voluntario_de_otra_fundacion_es_404(client, escenario):
    assert client.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ajeno']}/aceptar").status_code == 404
    assert client.put(f"/api/fundacion/{escenario['f1']}/voluntarios/no-existe/aceptar").status_code == 404
    assert db.voluntarios.find_one({"_id": ObjectId(escenario["ajeno"])})["estado"] == "PENDIENTE"


def test_la_fundacion_gestiona_lo_suyo(anonimo, escenario):
    h = con("FUNDACION", "x", escenario["f1"])
    assert anonimo.get(f"/api/dashboard/fundacion/{escenario['f1']}/voluntarios", headers=h).status_code == 200
    r = anonimo.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['beto']}/aceptar", headers=h)
    assert r.status_code == 200


def test_otra_fundacion_no_puede(anonimo, escenario):
    h = con("FUNDACION", "x", escenario["f2"])
    assert anonimo.get(f"/api/dashboard/fundacion/{escenario['f1']}/voluntarios", headers=h).status_code == 403
    r = anonimo.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['beto']}/aceptar", headers=h)
    assert r.status_code == 403
    assert db.voluntarios.find_one({"_id": ObjectId(escenario["ids"]["beto"])})["estado"] == "PENDIENTE"


def test_un_voluntario_no_puede(anonimo, escenario):
    h = con("VOLUNTARIO", "u9")
    url = f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['beto']}/aceptar"
    assert anonimo.put(url, headers=h).status_code == 403
    assert anonimo.get(f"/api/dashboard/fundacion/{escenario['f1']}/voluntarios", headers=h).status_code == 403


def test_sin_token_401(anonimo, escenario):
    assert anonimo.put(f"/api/fundacion/{escenario['f1']}/voluntarios/{escenario['ids']['beto']}/rechazar").status_code == 401
    assert anonimo.get(f"/api/dashboard/fundacion/{escenario['f1']}/voluntarios").status_code == 401


def test_vocabulario_de_spring_en_los_dashboards(client, escenario):
    """`Aprobado` cuenta como ACTIVO y un proyecto `ACTIVO` como en curso."""
    por_estado = {e["estado"]: e["cantidad"] for e in client.get(
        f"/api/dashboard/fundacion/{escenario['f1']}/voluntarios-por-estado").json()}
    assert por_estado["ACTIVO"] == 2  # Ana (ACTIVO) + Darío (Aprobado)
    assert client.get(f"/api/dashboard/fundacion/{escenario['f1']}/resumen").json()["proyectosActivos"] == 1
    assert client.get("/api/dashboard/admin/resumen").json()["voluntariosActivos"] == 2
