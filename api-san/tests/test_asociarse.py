from bson import ObjectId

from app.config import database as db
from tests.conftest import token
from tests.test_api import sembrar


def _voluntario(nombre="Eva"):
    uid = db.usuarios.insert_one({"nombre": nombre}).inserted_id
    return str(uid), {"Authorization": f"Bearer {token('VOLUNTARIO', str(uid))}"}


def _proyecto(nombre):
    return str(db.proyectos.find_one({"nombre": nombre})["_id"])


def test_catalogo_marca_en_cuales_participa_el_usuario(client):
    _, ana = sembrar()
    h = {"Authorization": f"Bearer {token('VOLUNTARIO', ana)}"}
    catalogo = {p["nombre"]: p for p in client.get("/api/proyectos", headers=h).json()}
    assert catalogo["Biblioteca"]["miEstado"] == "ACTIVO"
    assert catalogo["Taller"]["miEstado"] == "COMPLETADO"
    _, eva = _voluntario()
    catalogo = {p["nombre"]: p for p in client.get("/api/proyectos", headers=eva).json()}
    assert catalogo["Biblioteca"]["miEstado"] is None


def test_asociarse_crea_solicitud_pendiente(client):
    sembrar()
    uid, h = _voluntario()
    pid = _proyecto("Biblioteca")
    r = client.post(f"/api/proyectos/{pid}/asociarse", headers=h)
    assert r.status_code == 201
    assert r.json() == {"proyectoId": pid, "miEstado": "PENDIENTE"}
    doc = db.voluntarios.find_one({"usuarioId": uid, "proyectoId": pid})
    assert doc["estado"] == "PENDIENTE" and doc["fundacionId"] == db.proyectos.find_one({"nombre": "Biblioteca"})["fundacionId"]
    # Aparece en sus proyectos (dashboard del voluntario) con su estado.
    mios = client.get(f"/api/dashboard/voluntario/{uid}/proyectos", headers=h).json()
    assert [(p["nombre"], p["estado"], p["id"]) for p in mios] == [("Biblioteca", "PENDIENTE", pid)]
    # No se puede pedir dos veces.
    assert client.post(f"/api/proyectos/{pid}/asociarse", headers=h).status_code == 409
    assert db.voluntarios.count_documents({"usuarioId": uid}) == 1


def test_asociarse_de_nuevo_tras_un_rechazo(client):
    sembrar()
    uid, h = _voluntario()
    pid = _proyecto("Biblioteca")
    db.voluntarios.insert_one({"usuarioId": uid, "proyectoId": pid, "fundacionId": "f", "estado": "RECHAZADO"})
    r = client.post(f"/api/proyectos/{pid}/asociarse", headers=h)
    assert r.status_code == 201
    assert db.voluntarios.count_documents({"usuarioId": uid}) == 1
    assert db.voluntarios.find_one({"usuarioId": uid})["estado"] == "PENDIENTE"


def test_asociarse_validaciones(client):
    sembrar()
    uid, h = _voluntario()
    assert client.post(f"/api/proyectos/{ObjectId()}/asociarse", headers=h).status_code == 404
    db.proyectos.update_one({"nombre": "Taller"}, {"$set": {"estado": "TERMINADO"}})
    assert client.post(f"/api/proyectos/{_proyecto('Taller')}/asociarse", headers=h).status_code == 400
    # Una fundación (o un admin) no se asocia como voluntario.
    fundacion = {"Authorization": f"Bearer {token('FUNDACION', 'f-1')}"}
    assert client.post(f"/api/proyectos/{_proyecto('Biblioteca')}/asociarse", headers=fundacion).status_code == 403
    sin_token = client.post(f"/api/proyectos/{_proyecto('Biblioteca')}/asociarse", headers={"Authorization": ""})
    assert sin_token.status_code == 401


def test_desasociarse(client):
    manos, ana = sembrar()
    db.fundaciones.update_one({"_id": ObjectId(manos)}, {"$set": {"cantidadVoluntarios": 2}})
    h = {"Authorization": f"Bearer {token('VOLUNTARIO', ana)}"}
    pid = _proyecto("Biblioteca")  # Ana está ACTIVA aquí: cuenta como voluntaria de la fundación
    r = client.delete(f"/api/proyectos/{pid}/asociarse", headers=h)
    assert r.json() == {"proyectoId": pid, "miEstado": None}
    assert db.voluntarios.count_documents({"usuarioId": ana, "proyectoId": pid}) == 0
    assert db.voluntarios.count_documents({"usuarioId": ana}) == 1  # sigue en Taller
    assert db.fundaciones.find_one({"_id": ObjectId(manos)})["cantidadVoluntarios"] == 1
    assert client.delete(f"/api/proyectos/{pid}/asociarse", headers=h).status_code == 404


def test_desasociarse_de_una_solicitud_pendiente_no_baja_el_contador(client):
    manos, _ = sembrar()
    db.fundaciones.update_one({"_id": ObjectId(manos)}, {"$set": {"cantidadVoluntarios": 2}})
    uid, h = _voluntario()
    pid = _proyecto("Biblioteca")
    client.post(f"/api/proyectos/{pid}/asociarse", headers=h)
    assert client.delete(f"/api/proyectos/{pid}/asociarse", headers=h).status_code == 200
    assert db.fundaciones.find_one({"_id": ObjectId(manos)})["cantidadVoluntarios"] == 2
