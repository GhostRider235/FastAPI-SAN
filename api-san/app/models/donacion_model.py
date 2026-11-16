from app.config.database import donaciones
from app.models.comun import numero, suma_por_mes


def crear(documento):
    return donaciones.insert_one(documento).inserted_id


def recaudado_por_proyecto():
    """{proyectoId: suma de las donaciones APROBADAS}."""
    total = {}
    for d in donaciones.find({"estado": "APROBADA", "proyectoId": {"$exists": True}}, {"proyectoId": 1, "monto": 1}):
        total[d["proyectoId"]] = total.get(d["proyectoId"], 0) + numero(d.get("monto"))
    return total


def contar(filtro=None):
    return donaciones.count_documents(filtro or {})


def total_por_mes(meses):
    return suma_por_mes(donaciones, {}, "monto", meses)


def recientes(usuario_id, limite):
    return list(donaciones.find({"usuarioId": usuario_id}).sort("fecha", -1).limit(limite))


def fundaciones_de_usuario(usuario_id):
    return donaciones.distinct("fundacionId", {"usuarioId": usuario_id})
