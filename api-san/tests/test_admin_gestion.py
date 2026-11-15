from bson import ObjectId

from app.config import database as db
from tests.conftest import token
from tests.test_api import HOY, sembrar


def _como(rol, sub="u-1"):
    return {"Authorization": f"Bearer {token(rol, sub)}"}


def test_solo_admin(client):
    for rol in ("VOLUNTARIO", "FUNDACION"):
        h = _como(rol)
        assert client.get("/api/admin/usuarios", headers=h).status_code == 403
        assert client.get("/api/admin/fundaciones", headers=h).status_code == 403
        assert client.get("/api/admin/proyectos", headers=h).status_code == 403
        assert client.delete(f"/api/admin/usuarios/{ObjectId()}", headers=h).status_code == 403
        assert client.delete(f"/api/admin/fundaciones/{ObjectId()}", headers=h).status_code == 403


def test_listar_usuarios_con_participaciones(client):
    _, ana = sembrar()
    datos = client.get("/api/admin/usuarios").json()
    assert datos["total"] == 2
    por_nombre = {u["nombre"]: u for u in datos["items"]}
    assert por_nombre["Ana"]["rol"] == "VOLUNTARIO"
    assert por_nombre["Ana"]["id"] == ana
    assert {p["proyecto"] for p in por_nombre["Ana"]["participaciones"]} == {"Biblioteca", "Taller"}
    assert "passwordHash" not in por_nombre["Ana"]
    # Búsqueda y paginación
    assert client.get("/api/admin/usuarios?q=lui").json()["total"] == 1
    assert len(client.get("/api/admin/usuarios?limit=1").json()["items"]) == 1
    assert client.get("/api/admin/usuarios?limit=1000").status_code == 422


def test_eliminar_usuario(client):
    manos, ana = sembrar()
    assert client.delete(f"/api/admin/usuarios/{ana}").json() == {"eliminado": True, "participacionesEliminadas": 2}
    assert db.usuarios.count_documents({"_id": ObjectId(ana)}) == 0
    assert db.voluntarios.count_documents({"usuarioId": ana}) == 0
    assert client.delete(f"/api/admin/usuarios/{ana}").status_code == 404


def test_no_puede_eliminarse_a_si_mismo(client):
    _, ana = sembrar()
    assert client.delete(f"/api/admin/usuarios/{ana}", headers=_como("ADMIN", ana)).status_code == 400
    assert db.usuarios.count_documents({"_id": ObjectId(ana)}) == 1


def test_listar_fundaciones_con_proyectos(client):
    manos, _ = sembrar()
    datos = {f["nombre"]: f for f in client.get("/api/admin/fundaciones").json()}
    assert len(datos) == 3
    assert [p["nombre"] for p in datos["Manos Unidas"]["proyectos"]] == ["Biblioteca", "Taller"]
    assert datos["Manos Unidas"]["proyectos"][0]["avance"] == 50
    assert datos["Raíces Verdes"]["proyectos"] == []


def test_eliminar_fundacion_borra_proyectos_y_participaciones(client):
    manos, _ = sembrar()
    respuesta = client.delete(f"/api/admin/fundaciones/{manos}").json()
    assert respuesta == {"eliminado": True, "proyectosEliminados": 2, "participacionesEliminadas": 3}
    assert db.fundaciones.count_documents({"_id": ObjectId(manos)}) == 0
    assert db.proyectos.count_documents({}) == 0
    assert db.donaciones.count_documents({}) == 3  # el historial de donaciones se conserva
    assert client.delete(f"/api/admin/fundaciones/{manos}").status_code == 404


def test_listar_proyectos_con_detalle(client):
    sembrar()
    proyectos = {p["nombre"]: p for p in client.get("/api/admin/proyectos").json()}
    biblioteca = proyectos["Biblioteca"]
    assert biblioteca["fundacion"] == "Manos Unidas"
    assert biblioteca["estado"] == "EN_CURSO"
    assert biblioteca["avance"] == 50
    assert biblioteca["voluntarios"] == 2
    assert biblioteca["fechaInicio"] and biblioteca["fechaFin"]
    assert proyectos["Taller"]["voluntarios"] == 1


def test_cambiar_estado_de_fundacion(client):
    manos, _ = sembrar()
    for estado in ("RECHAZADA", "PENDIENTE", "APROBADA"):
        r = client.put(f"/api/admin/fundaciones/{manos}/estado", json={"estado": estado})
        assert r.json() == {"id": manos, "estado": estado}
        assert db.fundaciones.find_one({"_id": ObjectId(manos)})["estado"] == estado
    assert client.put(f"/api/admin/fundaciones/{manos}/estado", json={"estado": "OTRO"}).status_code == 422
    assert client.put(f"/api/admin/fundaciones/{ObjectId()}/estado", json={"estado": "APROBADA"}).status_code == 404
    assert client.put(f"/api/admin/fundaciones/{manos}/estado", json={"estado": "APROBADA"},
                      headers=_como("FUNDACION", manos)).status_code == 403


def test_listar_recargas_con_usuario(client):
    _, ana = sembrar()
    db.recargas.insert_many([
        {"usuarioId": ana, "monto": "1000000", "descripcion": "para donar", "fecha": HOY, "estado": "APROBADA",
         "comprobantePdf": "a.pdf"},
        {"usuarioId": ana, "monto": "50000", "descripcion": "", "fecha": HOY, "estado": "PENDIENTE"},
    ])
    datos = client.get("/api/admin/recargas").json()
    assert [r["estado"] for r in datos] == ["PENDIENTE", "APROBADA"]  # pendientes primero
    assert datos[0]["usuario"] == "Ana" and datos[0]["monto"] == 50000
    assert datos[0]["descripcion"] is None and datos[0]["comprobante"] is False
    assert datos[1]["monto"] == 1000000 and datos[1]["comprobante"] is True


def test_cambiar_estado_de_recarga(client):
    _, ana = sembrar()
    rid = db.recargas.insert_one({"usuarioId": ana, "monto": "1000", "estado": "PENDIENTE"}).inserted_id
    for estado in ("APROBADA", "RECHAZADA", "PENDIENTE"):
        r = client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": estado})
        assert r.json() == {"id": str(rid), "estado": estado}
        assert db.recargas.find_one({"_id": rid})["estado"] == estado
    assert db.usuarios.find_one({"_id": ObjectId(ana)}).get("saldo") is None  # no toca el saldo
    assert client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": "X"}).status_code == 422
    assert client.put(f"/api/admin/recargas/{ObjectId()}/estado", json={"estado": "APROBADA"}).status_code == 404
    assert client.get("/api/admin/recargas", headers=_como("VOLUNTARIO")).status_code == 403
