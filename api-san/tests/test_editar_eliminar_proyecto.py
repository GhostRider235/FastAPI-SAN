from datetime import datetime

import pytest
from bson import ObjectId

from app.config import database as db
from tests.conftest import token


def _fundacion(nombre="Manos Unidas", voluntarios=0):
    fid = str(db.fundaciones.insert_one(
        {"nombre": nombre, "estado": "APROBADA", "fondos": "0", "cantidadVoluntarios": voluntarios}).inserted_id)
    return fid, {"Authorization": f"Bearer {token('FUNDACION', fid, fid)}"}


def _proyecto(fid, nombre="Biblioteca", **extra):
    doc = {"nombre": nombre, "descripcion": "Libros y refuerzo escolar.", "fundacionId": fid, "estado": "ACTIVO",
           "fechaInicio": datetime(2026, 12, 1), "fechaFin": datetime(2027, 3, 1), "recibirDonaciones": True, **extra}
    return str(db.proyectos.insert_one(doc).inserted_id)


def _cambios(**extra):
    base = {
        "nombre": "Biblioteca renovada",
        "descripcion": "Más libros y un taller de lectura.",
        "fechaInicio": "2026-12-15",
        "fechaFin": "2027-04-01",
        "recibirDonaciones": False,
    }
    return {**base, **extra}


def _url(fid, pid):
    return f"/api/fundacion/{fid}/proyectos/{pid}"


def _voluntario(nombre="Eva", saldo=None):
    doc = {"nombre": nombre, "email": f"{nombre}{ObjectId()}@c.com"}
    if saldo:
        doc["saldo"] = saldo
    uid = str(db.usuarios.insert_one(doc).inserted_id)
    return uid, {"Authorization": f"Bearer {token('VOLUNTARIO', uid)}"}


def _participacion(uid, pid, fid, estado):
    db.voluntarios.insert_one({"usuarioId": uid, "proyectoId": pid, "fundacionId": fid, "estado": estado})


# ------------------------------------------------------------------ editar
def test_editar_cambia_los_datos_y_se_ve_en_el_panel_y_el_catalogo(client):
    fid, h = _fundacion()
    pid = _proyecto(fid)
    r = client.put(_url(fid, pid), json=_cambios(), headers=h)
    assert r.status_code == 200
    p = r.json()
    assert p["id"] == pid and p["nombre"] == "Biblioteca renovada" and p["recibirDonaciones"] is False
    assert (p["fechaInicio"], p["fechaFin"]) == ("2026-12-15", "2027-04-01")
    assert p["estado"] == "ACTIVO"  # sin enviar estado, no cambia
    guardado = db.proyectos.find_one({"_id": ObjectId(pid)})
    assert guardado["nombre"] == "Biblioteca renovada" and guardado["fundacionId"] == fid
    assert db.proyectos.count_documents({}) == 1  # se editó, no se duplicó

    panel = client.get(f"/api/dashboard/fundacion/{fid}/proyectos", headers=h).json()
    assert panel[0]["id"] == pid and panel[0]["nombre"] == "Biblioteca renovada"
    assert panel[0]["descripcion"] == "Más libros y un taller de lectura." and panel[0]["recibirDonaciones"] is False
    _, hv = _voluntario()
    cat = next(x for x in client.get("/api/proyectos", headers=hv).json() if x["id"] == pid)
    assert cat["nombre"] == "Biblioteca renovada" and cat["recibirDonaciones"] is False


def test_editar_el_estado_y_terminar_cierra_el_proyecto(client):
    fid, h = _fundacion()
    pid = _proyecto(fid)
    assert client.put(_url(fid, pid), json=_cambios(estado="PAUSADO"), headers=h).json()["estado"] == "PAUSADO"
    assert client.put(_url(fid, pid), json=_cambios(estado="TERMINADO"), headers=h).json()["estado"] == "TERMINADO"
    # un proyecto terminado ya no acepta voluntarios nuevos
    _, hv = _voluntario()
    assert client.post(f"/api/proyectos/{pid}/asociarse", headers=hv).status_code == 400
    # y se puede reactivar
    assert client.put(_url(fid, pid), json=_cambios(estado="ACTIVO"), headers=h).json()["estado"] == "ACTIVO"


def test_editar_un_proyecto_antiguo_sin_descripcion_ni_fechas(client):
    fid, h = _fundacion()
    pid = str(db.proyectos.insert_one({"nombre": "Viejo", "fundacionId": fid, "estado": "en_ejecucion"}).inserted_id)
    r = client.put(_url(fid, pid), json=_cambios(), headers=h)
    assert r.status_code == 200 and r.json()["estado"] == "en_ejecucion"  # no se toca el estado si no se envía


def test_nombre_puede_quedarse_igual_pero_no_copiar_el_de_otro_proyecto(client):
    fid, h = _fundacion()
    otra, _ = _fundacion("Raíces Verdes")
    a, b = _proyecto(fid, "Biblioteca"), _proyecto(fid, "Huerta")
    _proyecto(otra, "Taller")
    assert client.put(_url(fid, a), json=_cambios(nombre="Biblioteca"), headers=h).status_code == 200  # el suyo
    assert client.put(_url(fid, a), json=_cambios(nombre="biblioteca "), headers=h).status_code == 200  # solo cambia el formato
    r = client.put(_url(fid, a), json=_cambios(nombre="HUERTA"), headers=h)
    assert r.status_code == 409 and r.json()["detail"] == "Ya tienes un proyecto con ese nombre"
    assert db.proyectos.find_one({"_id": ObjectId(a)})["nombre"] == "biblioteca"  # el rechazo no cambió nada
    # usar un nombre que otra fundación ya tiene sí está permitido
    assert client.put(_url(fid, b), json=_cambios(nombre="Taller"), headers=h).status_code == 200
    assert db.proyectos.count_documents({"fundacionId": otra}) == 1


def test_editar_permisos_y_proyectos_ajenos(client, anonimo):
    fid, h = _fundacion()
    otra, h_otra = _fundacion("Otra")
    pid = _proyecto(fid)
    ajeno = _proyecto(otra, "De otra")
    _, h_vol = _voluntario()
    assert anonimo.put(_url(fid, pid), json=_cambios()).status_code == 401
    assert client.put(_url(fid, pid), json=_cambios(), headers=h_otra).status_code == 403  # fundación ajena
    assert client.put(_url(fid, pid), json=_cambios(), headers=h_vol).status_code == 403  # voluntario
    # un proyecto de otra fundación no se puede editar colándolo por la URL propia
    assert client.put(_url(fid, ajeno), json=_cambios(), headers=h).status_code == 404
    assert client.put(_url(fid, str(ObjectId())), json=_cambios(), headers=h).status_code == 404
    assert client.put(_url(fid, "no-es-un-id"), json=_cambios(), headers=h).status_code == 404
    assert db.proyectos.find_one({"_id": ObjectId(ajeno)})["nombre"] == "De otra"
    assert db.proyectos.find_one({"_id": ObjectId(pid)})["nombre"] == "Biblioteca"
    # el administrador sí puede
    assert client.put(_url(fid, pid), json=_cambios()).status_code == 200


@pytest.mark.parametrize("cambio", [
    {"nombre": "A"},
    {"descripcion": "corta"},
    {"fechaFin": "2026-11-30"},  # antes del inicio (2026-12-15)
    {"estado": "BORRADO"},
    {"estado": "terminado"},
])
def test_editar_datos_invalidos(client, cambio):
    fid, h = _fundacion()
    pid = _proyecto(fid)
    assert client.put(_url(fid, pid), json=_cambios(**cambio), headers=h).status_code == 422
    assert db.proyectos.find_one({"_id": ObjectId(pid)})["nombre"] == "Biblioteca"


# ---------------------------------------------------------------- eliminar
def test_eliminar_borra_el_proyecto_y_sus_participaciones_pero_conserva_las_donaciones(client):
    fid, h = _fundacion(voluntarios=3)
    pid, otro = _proyecto(fid), _proyecto(fid, "Huerta")
    usuarios = [_voluntario(n)[0] for n in ("Ana", "Beto", "Carla", "Dani")]
    for uid, estado in zip(usuarios, ["ACTIVO", "PAUSADO", "COMPLETADO", "PENDIENTE"], strict=True):
        _participacion(uid, pid, fid, estado)
    _participacion(usuarios[0], otro, fid, "ACTIVO")  # participación en OTRO proyecto: no se toca
    db.donaciones.insert_one({"proyectoId": pid, "fundacionId": fid, "usuarioId": usuarios[0], "monto": "5000",
                              "estado": "APROBADA", "nombreProyecto": "Biblioteca"})

    r = client.delete(_url(fid, pid), headers=h)
    assert r.status_code == 200 and r.json() == {"eliminado": True, "participacionesEliminadas": 4}
    assert db.proyectos.find_one({"_id": ObjectId(pid)}) is None and db.proyectos.count_documents({}) == 1
    assert db.voluntarios.count_documents({"proyectoId": pid}) == 0
    assert db.voluntarios.count_documents({"proyectoId": otro}) == 1  # el otro proyecto sigue igual
    assert db.donaciones.count_documents({"proyectoId": pid}) == 1  # el dinero donado se conserva
    # cantidadVoluntarios baja solo por las participaciones que contaban (ACTIVO, PAUSADO, COMPLETADO)
    assert db.fundaciones.find_one({"_id": ObjectId(fid)})["cantidadVoluntarios"] == 0
    nombres = [p["nombre"] for p in client.get(f"/api/dashboard/fundacion/{fid}/proyectos", headers=h).json()]
    assert nombres == ["Huerta"]


def test_el_voluntario_deja_de_ver_y_de_poder_donar_a_un_proyecto_eliminado(client):
    fid, h = _fundacion()
    pid = _proyecto(fid)
    uid, hv = _voluntario(saldo="10000")
    _participacion(uid, pid, fid, "ACTIVO")
    assert client.delete(_url(fid, pid), headers=h).status_code == 200
    assert client.get(f"/api/dashboard/voluntario/{uid}/proyectos", headers=hv).json() == []
    assert client.post(f"/api/proyectos/{pid}/donar", json={"monto": 1000}, headers=hv).status_code == 404
    assert db.usuarios.find_one({"_id": ObjectId(uid)})["saldo"] == "10000"


def test_eliminar_sin_participaciones_y_el_contador_no_baja_de_cero(client):
    fid, h = _fundacion(voluntarios=0)
    pid = _proyecto(fid)
    _participacion("x", pid, fid, "ACTIVO")  # cuenta, pero la fundación ya estaba en 0
    assert client.delete(_url(fid, pid), headers=h).status_code == 200
    assert db.fundaciones.find_one({"_id": ObjectId(fid)})["cantidadVoluntarios"] == 0
    vacio = _proyecto(fid, "Vacío")
    assert client.delete(_url(fid, vacio), headers=h).json() == {"eliminado": True, "participacionesEliminadas": 0}


def test_eliminar_permisos_y_repeticion(client, anonimo):
    fid, h = _fundacion()
    otra, h_otra = _fundacion("Otra")
    pid, ajeno = _proyecto(fid), _proyecto(otra, "De otra")
    _, h_vol = _voluntario()
    assert anonimo.delete(_url(fid, pid)).status_code == 401
    assert client.delete(_url(fid, pid), headers=h_otra).status_code == 403
    assert client.delete(_url(fid, pid), headers=h_vol).status_code == 403
    assert client.delete(_url(fid, ajeno), headers=h).status_code == 404  # de otra fundación
    assert db.proyectos.count_documents({}) == 2  # nada se borró
    assert client.delete(_url(fid, pid), headers=h).status_code == 200
    assert client.delete(_url(fid, pid), headers=h).status_code == 404  # ya no existe
    assert client.delete(_url(fid, str(ObjectId())), headers=h).status_code == 404
    assert client.delete(_url(otra, ajeno)).status_code == 200  # el admin sí puede
