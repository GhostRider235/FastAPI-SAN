from datetime import datetime

import pytest
from bson import ObjectId

from app.config import database as db
from tests.conftest import token

HOY = datetime.now().date()


def _fundacion(nombre="Manos Unidas"):
    fid = str(db.fundaciones.insert_one({"nombre": nombre, "estado": "APROBADA", "fondos": "0"}).inserted_id)
    return fid, {"Authorization": f"Bearer {token('FUNDACION', fid, fid)}"}


def _datos(**extra):
    base = {
        "nombre": "Biblioteca comunitaria",
        "descripcion": "Libros y refuerzo escolar para niños del barrio.",
        "fechaInicio": "2026-12-01",
        "fechaFin": "2027-03-01",
    }
    return {**base, **extra}


def test_la_fundacion_crea_un_proyecto_activo(client):
    fid, h = _fundacion()
    r = client.post(f"/api/fundacion/{fid}/proyectos", json=_datos(), headers=h)
    assert r.status_code == 201
    p = r.json()
    assert p["nombre"] == "Biblioteca comunitaria" and p["estado"] == "ACTIVO"
    assert (p["fechaInicio"], p["fechaFin"]) == ("2026-12-01", "2027-03-01")
    assert p["recibirDonaciones"] is True  # por defecto recibe donaciones
    guardado = db.proyectos.find_one({"_id": ObjectId(p["id"])})
    assert guardado["fundacionId"] == fid and guardado["voluntariosIds"] == []
    assert isinstance(guardado["fechaInicio"], datetime) and guardado["estado"] == "ACTIVO"


def test_recibir_donaciones_se_respeta_y_los_espacios_se_recortan(client):
    fid, h = _fundacion()
    r = client.post(f"/api/fundacion/{fid}/proyectos",
                    json=_datos(nombre="  Huerta  ", recibirDonaciones=False), headers=h)
    assert r.status_code == 201 and r.json()["nombre"] == "Huerta" and r.json()["recibirDonaciones"] is False


def test_aparece_en_el_panel_de_la_fundacion_y_en_el_catalogo(client):
    fid, h = _fundacion()
    client.post(f"/api/fundacion/{fid}/proyectos", json=_datos(), headers=h)
    mios = client.get(f"/api/dashboard/fundacion/{fid}/proyectos", headers=h).json()
    assert [p["nombre"] for p in mios] == ["Biblioteca comunitaria"] and mios[0]["estado"] == "ACTIVO"
    resumen = client.get(f"/api/dashboard/fundacion/{fid}/resumen", headers=h).json()
    assert resumen["proyectosActivos"] == 1  # cuenta como activo para los dashboards

    uid = str(db.usuarios.insert_one({"nombre": "Eva", "email": "eva@c.com"}).inserted_id)
    hv = {"Authorization": f"Bearer {token('VOLUNTARIO', uid)}"}
    cat = client.get("/api/proyectos", headers=hv).json()
    p = next(x for x in cat if x["nombre"] == "Biblioteca comunitaria")
    assert p["fundacion"] == "Manos Unidas" and p["recibirDonaciones"] is True and p["miEstado"] is None
    # un voluntario ya puede pedir unirse al proyecto nuevo
    assert client.post(f"/api/proyectos/{p['id']}/asociarse", headers=hv).status_code == 201


def test_el_avance_se_calcula_con_las_fechas(client):
    fid, h = _fundacion()
    r = client.post(f"/api/fundacion/{fid}/proyectos",
                    json=_datos(fechaInicio="2020-01-01", fechaFin="2020-12-31"), headers=h)
    assert r.json()["avance"] == 100  # ya terminó
    r = client.post(f"/api/fundacion/{fid}/proyectos",
                    json=_datos(nombre="Futuro", fechaInicio="2999-01-01", fechaFin="2999-12-31"), headers=h)
    assert r.json()["avance"] == 0  # aún no empieza


def test_nombre_repetido_solo_dentro_de_la_misma_fundacion(client):
    fid, h = _fundacion()
    otra, h2 = _fundacion("Raíces Verdes")
    assert client.post(f"/api/fundacion/{fid}/proyectos", json=_datos(), headers=h).status_code == 201
    r = client.post(f"/api/fundacion/{fid}/proyectos", json=_datos(nombre="BIBLIOTECA COMUNITARIA"), headers=h)
    assert r.status_code == 409 and r.json()["detail"] == "Ya tienes un proyecto con ese nombre"
    assert db.proyectos.count_documents({"fundacionId": fid}) == 1
    # otra fundación sí puede usar ese nombre
    assert client.post(f"/api/fundacion/{otra}/proyectos", json=_datos(), headers=h2).status_code == 201


def test_permisos(client, anonimo):
    fid, _ = _fundacion()
    _, h_otra = _fundacion("Otra")
    uid = str(db.usuarios.insert_one({"nombre": "Eva", "email": "e@c.com"}).inserted_id)
    h_vol = {"Authorization": f"Bearer {token('VOLUNTARIO', uid)}"}
    url = f"/api/fundacion/{fid}/proyectos"
    assert anonimo.post(url, json=_datos()).status_code == 401
    assert client.post(url, json=_datos(), headers=h_otra).status_code == 403  # fundación ajena
    assert client.post(url, json=_datos(), headers=h_vol).status_code == 403  # voluntario
    assert db.proyectos.count_documents({}) == 0
    # el administrador sí puede crear para cualquier fundación (el cliente trae token ADMIN)
    assert client.post(url, json=_datos()).status_code == 201
    assert client.post(f"/api/fundacion/{ObjectId()}/proyectos", json=_datos()).status_code == 404


@pytest.mark.parametrize("cambio", [
    {"nombre": "A"},
    {"nombre": "x" * 101},
    {"descripcion": "corta"},
    {"descripcion": "x" * 1001},
    {"fechaInicio": "no-es-fecha"},
    {"fechaFin": "2026-11-30"},  # antes del inicio (2026-12-01)
    {"recibirDonaciones": "tal vez"},
])
def test_datos_invalidos(client, cambio):
    fid, h = _fundacion()
    assert client.post(f"/api/fundacion/{fid}/proyectos", json=_datos(**cambio), headers=h).status_code == 422
    assert db.proyectos.count_documents({}) == 0


def test_faltan_campos_y_fin_igual_a_inicio_es_valido(client):
    fid, h = _fundacion()
    url = f"/api/fundacion/{fid}/proyectos"
    for campo in ("nombre", "descripcion", "fechaInicio", "fechaFin"):
        sin = {k: v for k, v in _datos().items() if k != campo}
        assert client.post(url, json=sin, headers=h).status_code == 422, campo
    assert client.post(url, json=_datos(fechaFin="2026-12-01"), headers=h).status_code == 201  # proyecto de un día
