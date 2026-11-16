from app.config.database import recargas
from app.models.comun import clave, por_id

ESTADOS = ["APROBADA", "PENDIENTE", "RECHAZADA"]


def todas():
    return list(recargas.find().sort("fecha", -1))


def buscar(recarga_id):
    return por_id(recargas, recarga_id)


def cambiar_estado_y_acreditacion(recarga_id, estado, desde, hacia):
    """Cambia el estado y la marca `acreditada` solo si la marca sigue valiendo `desde`.

    Devuelve False si otro proceso ya la cambió (así el saldo no se acredita dos veces)."""
    r = recargas.update_one(
        {"_id": clave(recarga_id), "acreditada": desde}, {"$set": {"estado": estado, "acreditada": hacia}}
    )
    return r.matched_count == 1


def cambiar_estado(recarga_id, estado):
    recargas.update_one({"_id": clave(recarga_id)}, {"$set": {"estado": estado}})


def por_usuario(usuario_id):
    """Recargas de un usuario, las más recientes primero (el id puede estar guardado como texto o como ObjectId)."""
    return list(recargas.find({"usuarioId": {"$in": [str(usuario_id), clave(usuario_id)]}}).sort("fecha", -1))


def crear(documento):
    return recargas.insert_one(documento).inserted_id
