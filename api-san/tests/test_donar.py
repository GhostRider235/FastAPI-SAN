from datetime import datetime

import pytest
from bson import ObjectId

from app.config import comprobantes
from app.config import database as db
from app.models.comun import SaldoInsuficiente, mover_dinero
from tests.conftest import token

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def _h(rol, uid):
    return {"Authorization": f"Bearer {token(rol, uid)}"}


def _escenario(saldo="100000", estado_participacion="ACTIVO", recibe=True, estado_proyecto="ACTIVO"):
    """Un voluntario con saldo, asociado a un proyecto de una fundación con $5.000 en fondos."""
    fundacion = str(db.fundaciones.insert_one({"nombre": "Manos Unidas", "fondos": "5000", "estado": "APROBADA"}).inserted_id)
    proyecto = str(db.proyectos.insert_one({
        "nombre": "Biblioteca", "fundacionId": fundacion, "estado": estado_proyecto, "recibirDonaciones": recibe,
        "fechaInicio": datetime(2026, 1, 1), "fechaFin": datetime(2026, 12, 31), "descripcion": "Libros",
    }).inserted_id)
    usuario = {"nombre": "Eva", "email": f"eva{ObjectId()}@correo.com"}  # único: otras pruebas crean un índice
    if saldo is not None:
        usuario["saldo"] = saldo
    uid = str(db.usuarios.insert_one(usuario).inserted_id)
    if estado_participacion:
        db.voluntarios.insert_one({"usuarioId": uid, "proyectoId": proyecto, "fundacionId": fundacion,
                                   "estado": estado_participacion})
    return uid, proyecto, fundacion


def _donar(client, uid, proyecto, monto):
    return client.post(f"/api/proyectos/{proyecto}/donar", json={"monto": monto}, headers=_h("VOLUNTARIO", uid))


def _saldo(uid):
    return db.usuarios.find_one({"_id": ObjectId(uid)}).get("saldo")


def _fondos(fid):
    return db.fundaciones.find_one({"_id": ObjectId(fid)}).get("fondos")


# ---- Donar ----
def test_donar_descuenta_saldo_suma_fondos_y_registra_la_donacion(client):
    uid, proyecto, fid = _escenario()
    r = _donar(client, uid, proyecto, 30000)
    assert r.status_code == 201
    assert r.json()["monto"] == 30000 and r.json()["saldo"] == 70000 and r.json()["proyectoId"] == proyecto
    assert _saldo(uid) == "70000" and _fondos(fid) == "35000"
    d = db.donaciones.find_one({"usuarioId": uid})
    assert (d["monto"], d["proyectoId"], d["fundacionId"], d["estado"]) == ("30000", proyecto, fid, "APROBADA")
    assert (d["nombreProyecto"], d["nombreFundacion"], d["nombreUsuario"]) == ("Biblioteca", "Manos Unidas", "Eva")
    # aparece en "mis donaciones recientes" del voluntario
    rec = client.get(f"/api/dashboard/voluntario/{uid}/donaciones-recientes", headers=_h("VOLUNTARIO", uid)).json()
    assert rec[0]["monto"] == 30000 and rec[0]["fundacion"] == "Manos Unidas"
    # todo el saldo se puede donar, y ya no queda nada
    assert _donar(client, uid, proyecto, 70000).json()["saldo"] == 0 and _saldo(uid) == "0"
    assert _donar(client, uid, proyecto, 1).status_code == 409


@pytest.mark.parametrize("estado", ["ACTIVO", "PAUSADO", "COMPLETADO", "Aprobado"])
def test_donar_permitido_si_participa(client, estado):
    uid, proyecto, _ = _escenario(estado_participacion=estado)
    assert _donar(client, uid, proyecto, 1000).status_code == 201


@pytest.mark.parametrize("estado", [None, "PENDIENTE", "RECHAZADO"])
def test_donar_exige_estar_asociado(client, estado):
    uid, proyecto, fid = _escenario(estado_participacion=estado)
    r = _donar(client, uid, proyecto, 1000)
    assert r.status_code == 403 and "participas" in r.json()["detail"]
    assert _saldo(uid) == "100000" and _fondos(fid) == "5000" and db.donaciones.count_documents({}) == 0


def test_donar_saldo_insuficiente_no_cambia_nada(client):
    uid, proyecto, fid = _escenario(saldo="500")
    r = _donar(client, uid, proyecto, 1000)
    assert r.status_code == 409 and "Saldo insuficiente" in r.json()["detail"]
    assert _saldo(uid) == "500" and _fondos(fid) == "5000" and db.donaciones.count_documents({}) == 0
    # un usuario sin campo saldo cuenta como saldo 0
    sin, proyecto2, _ = _escenario(saldo=None)
    assert _donar(client, sin, proyecto2, 1).status_code == 409


def test_donar_proyecto_que_no_recibe_o_ya_termino(client):
    uid, proyecto, _ = _escenario(recibe=False)
    r = _donar(client, uid, proyecto, 1000)
    assert r.status_code == 400 and "no recibe" in r.json()["detail"]
    uid, proyecto, _ = _escenario(estado_proyecto="TERMINADO")
    assert _donar(client, uid, proyecto, 1000).status_code == 400
    assert db.donaciones.count_documents({}) == 0


def test_donar_valida_monto_rol_y_existencia(client, anonimo):
    uid, proyecto, _ = _escenario()
    for monto in (0, -5, 10000001, 1.5, "abc", None):
        assert _donar(client, uid, proyecto, monto).status_code == 422, monto
    assert client.post(f"/api/proyectos/{proyecto}/donar", json={"monto": 1000},
                       headers=_h("ADMIN", "admin-1")).status_code == 403
    assert anonimo.post(f"/api/proyectos/{proyecto}/donar", json={"monto": 1000}).status_code == 401
    assert _donar(client, uid, str(ObjectId()), 1000).status_code == 404
    assert _donar(client, str(ObjectId()), proyecto, 1000).status_code == 404
    assert _saldo(uid) == "100000" and db.donaciones.count_documents({}) == 0


def test_donar_deshace_el_saldo_si_falla_el_registro(client, monkeypatch):
    uid, proyecto, fid = _escenario()

    def falla(_):
        raise RuntimeError("base caída")

    monkeypatch.setattr("app.controllers.donacion_controller.donacion_model.crear", falla)
    with pytest.raises(RuntimeError):
        _donar(client, uid, proyecto, 20000)
    assert _saldo(uid) == "100000" and _fondos(fid) == "5000"  # se devolvió todo


# ---- Saldo: recargas aprobadas ----
def test_aprobar_recarga_acredita_el_saldo_una_sola_vez(client):
    uid, _, _ = _escenario(saldo="1000")
    rid = db.recargas.insert_one({"usuarioId": uid, "monto": "50000", "estado": "PENDIENTE", "acreditada": False}).inserted_id
    for _ in range(2):  # aprobar dos veces no suma dos veces
        assert client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": "APROBADA"}).status_code == 200
    assert _saldo(uid) == "51000"
    assert db.recargas.find_one({"_id": rid})["acreditada"] is True
    # quitar la aprobación devuelve el saldo; volver a aprobar lo acredita de nuevo
    client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": "RECHAZADA"})
    assert _saldo(uid) == "1000" and db.recargas.find_one({"_id": rid})["estado"] == "RECHAZADA"
    client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": "APROBADA"})
    assert _saldo(uid) == "51000"


def test_no_se_quita_la_aprobacion_si_el_saldo_ya_se_uso(client):
    uid, proyecto, _ = _escenario(saldo="0")
    rid = db.recargas.insert_one({"usuarioId": uid, "monto": "50000", "estado": "PENDIENTE", "acreditada": False}).inserted_id
    client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": "APROBADA"})
    assert _donar(client, uid, proyecto, 40000).status_code == 201  # queda 10.000
    r = client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": "PENDIENTE"})
    assert r.status_code == 409 and "ya usó" in r.json()["detail"]
    assert _saldo(uid) == "10000"
    assert db.recargas.find_one({"_id": rid})["estado"] == "APROBADA"  # sigue aprobada
    assert db.recargas.find_one({"_id": rid})["acreditada"] is True


def test_recargas_antiguas_sin_marca_no_tocan_el_saldo(client):
    uid, _, _ = _escenario(saldo="900000")
    rid = db.recargas.insert_one({"usuarioId": uid, "monto": "1000000", "estado": "APROBADA"}).inserted_id
    for estado in ("PENDIENTE", "APROBADA", "RECHAZADA"):
        assert client.put(f"/api/admin/recargas/{rid}/estado", json={"estado": estado}).status_code == 200
    assert _saldo(uid) == "900000"


def test_flujo_completo_recargar_aprobar_y_donar(client, tmp_path, monkeypatch):
    monkeypatch.setattr(comprobantes, "CARPETA", tmp_path / "c")
    uid, proyecto, fid = _escenario(saldo=None)
    r = client.post("/api/recargas", data={"monto": "80000", "tipoPago": "NEQUI"},
                    files={"comprobante": ("c.png", PNG)}, headers=_h("VOLUNTARIO", uid))
    assert r.status_code == 201 and _saldo(uid) is None  # pendiente: aún no hay saldo
    assert _donar(client, uid, proyecto, 1000).status_code == 409
    client.put(f"/api/admin/recargas/{r.json()['id']}/estado", json={"estado": "APROBADA"})
    assert _saldo(uid) == "80000"
    assert _donar(client, uid, proyecto, 25000).json()["saldo"] == 55000
    assert _fondos(fid) == "30000"
    assert client.get("/api/auth/me", headers=_h("VOLUNTARIO", uid)).json()["saldo"] == 55000


def test_me_y_catalogo_traen_saldo_y_datos_del_proyecto(client):
    uid, proyecto, _ = _escenario(saldo="12500")
    assert client.get("/api/auth/me", headers=_h("VOLUNTARIO", uid)).json()["saldo"] == 12500
    p = next(x for x in client.get("/api/proyectos", headers=_h("VOLUNTARIO", uid)).json() if x["id"] == proyecto)
    assert p["recibirDonaciones"] is True and p["descripcion"] == "Libros"
    assert (p["fechaInicio"], p["fechaFin"]) == ("2026-01-01", "2026-12-31")


# ---- mover_dinero ----
def test_mover_dinero_maneja_texto_decimales_y_limites():
    uid = db.usuarios.insert_one({"nombre": "A", "saldo": "100.50"}).inserted_id
    assert mover_dinero(db.usuarios, uid, "saldo", 49.5) == 150
    assert db.usuarios.find_one({"_id": uid})["saldo"] == "150"
    assert mover_dinero(db.usuarios, uid, "saldo", "0.25") and db.usuarios.find_one({"_id": uid})["saldo"] == "150.25"
    with pytest.raises(SaldoInsuficiente) as e:
        mover_dinero(db.usuarios, uid, "saldo", -1000)
    assert e.value.disponible == 150.25
    assert mover_dinero(db.usuarios, ObjectId(), "saldo", 1) is None  # no existe


def test_mover_dinero_reintenta_si_otro_proceso_cambia_el_valor(monkeypatch):
    uid = db.usuarios.insert_one({"nombre": "A", "saldo": "100"}).inserted_id
    original = db.usuarios.update_one
    llamadas = []

    def con_carrera(filtro, cambio, *a, **k):
        if not llamadas:  # la primera vez alguien se adelanta y cambia el saldo
            llamadas.append(1)
            original({"_id": uid}, {"$set": {"saldo": "300"}})
        return original(filtro, cambio, *a, **k)

    monkeypatch.setattr(db.usuarios, "update_one", con_carrera)
    assert mover_dinero(db.usuarios, uid, "saldo", -50) == 250  # se basó en 300, no en 100
    assert db.usuarios.find_one({"_id": uid})["saldo"] == "250"


def test_catalogo_trae_los_datos_que_usa_la_prediccion(client):
    uid, proyecto, fid = _escenario()
    db.fundaciones.update_one({"_id": ObjectId(fid)}, {"$set": {"sector": "Educación"}})
    otro = db.usuarios.insert_one({"nombre": "Luis", "email": f"luis{ObjectId()}@c.com"}).inserted_id
    db.voluntarios.insert_many([
        {"usuarioId": str(otro), "proyectoId": proyecto, "fundacionId": fid, "estado": "PAUSADO"},
        {"usuarioId": "x", "proyectoId": proyecto, "fundacionId": fid, "estado": "PENDIENTE"},  # no cuenta
        {"usuarioId": "y", "proyectoId": proyecto, "fundacionId": fid, "estado": "RECHAZADO"},  # no cuenta
    ])
    db.donaciones.insert_many([
        {"proyectoId": proyecto, "monto": 1000.0, "estado": "APROBADA"},
        {"proyectoId": proyecto, "monto": "2500", "estado": "APROBADA"},
        {"proyectoId": proyecto, "monto": 99999, "estado": "PENDIENTE"},  # no cuenta
        {"proyectoId": proyecto, "monto": 88888, "estado": "RECHAZADA"},  # no cuenta
    ])
    p = next(x for x in client.get("/api/proyectos", headers=_h("VOLUNTARIO", uid)).json() if x["id"] == proyecto)
    assert p["voluntarios"] == 2  # el donante (ACTIVO) y Luis (PAUSADO)
    assert p["fondosRecaudados"] == 3500
    assert (p["estadoFundacion"], p["sectorFundacion"]) == ("APROBADA", "Educación")
    assert p["fundacion"] == "Manos Unidas"
    # un proyecto sin participantes ni donaciones sale con ceros
    solo = db.proyectos.insert_one({"nombre": "Vacío", "fundacionId": fid, "estado": "ACTIVO"}).inserted_id
    v = next(x for x in client.get("/api/proyectos", headers=_h("VOLUNTARIO", uid)).json() if x["id"] == str(solo))
    assert (v["voluntarios"], v["fondosRecaudados"]) == (0, 0)
