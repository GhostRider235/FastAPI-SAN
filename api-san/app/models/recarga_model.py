from app.config.database import recargas
from app.models.comun import clave, por_id

ESTADOS = ["APROBADA", "PENDIENTE", "RECHAZADA"]


def todas():
    return list(recargas.find().sort("fecha", -1))


def buscar(recarga_id):
    return por_id(recargas, recarga_id)


def cambiar_estado(recarga_id, estado):
    recargas.update_one({"_id": clave(recarga_id)}, {"$set": {"estado": estado}})
