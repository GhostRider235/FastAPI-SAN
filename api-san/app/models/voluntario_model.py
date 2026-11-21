from app.config.database import voluntarios
from app.models.comun import clave

ESTADOS = ["ACTIVO", "PAUSADO", "COMPLETADO"]

# Spring Boot guarda "Aprobado" cuando acepta a un voluntario: equivale a ACTIVO.
SINONIMOS = {
    "ACTIVO": ["ACTIVO", "APROBADO", "Aprobado"],
    "PAUSADO": ["PAUSADO"],
    "COMPLETADO": ["COMPLETADO"],
}


def normalizar_estado(estado):
    """Devuelve el estado en el vocabulario de la API (PENDIENTE, ACTIVO, PAUSADO,
    COMPLETADO, RECHAZADO)."""
    e = str(estado or "").upper()
    return "ACTIVO" if e == "APROBADO" else e


def usuarios_activos():
    return len(voluntarios.distinct("usuarioId", {"estado": {"$in": SINONIMOS["ACTIVO"]}}))


def usuarios_inscritos(fundacion_id):
    return len(voluntarios.distinct("usuarioId", {"fundacionId": fundacion_id}))


def contar_por_estado(fundacion_id):
    return {
        estado: voluntarios.count_documents({"fundacionId": fundacion_id, "estado": {"$in": SINONIMOS[estado]}})
        for estado in ESTADOS
    }


def por_usuario(usuario_id):
    return list(voluntarios.find({"usuarioId": usuario_id}))


def de_fundacion(fundacion_id):
    return list(voluntarios.find({"fundacionId": fundacion_id}))


def buscar(voluntario_id):
    return voluntarios.find_one({"_id": clave(voluntario_id)})


def cambiar_estado(voluntario_id, estado):
    voluntarios.update_one({"_id": clave(voluntario_id)}, {"$set": {"estado": estado}})

def de_usuarios(usuario_ids):
    return list(voluntarios.find({"usuarioId": {"$in": list(usuario_ids)}}))


def estados_por_proyecto():
    """{proyectoId: participaciones que cuentan (ACTIVO, PAUSADO o COMPLETADO)}."""
    conteo = {}
    for p in voluntarios.find({}, {"proyectoId": 1, "estado": 1}):
        if normalizar_estado(p.get("estado")) in ESTADOS:
            conteo[p.get("proyectoId")] = conteo.get(p.get("proyectoId"), 0) + 1
    return conteo


def eliminar_de_usuario(usuario_id):
    return voluntarios.delete_many({"usuarioId": usuario_id}).deleted_count


def de_proyecto(proyecto_id):
    return list(voluntarios.find({"proyectoId": str(proyecto_id)}))


def eliminar_de_proyecto(proyecto_id):
    return voluntarios.delete_many({"proyectoId": str(proyecto_id)}).deleted_count


def eliminar_de_fundacion(fundacion_id):
    return voluntarios.delete_many({"fundacionId": fundacion_id}).deleted_count

def participacion(usuario_id, proyecto_id):
    return voluntarios.find_one({"usuarioId": usuario_id, "proyectoId": proyecto_id})


def crear(documento):
    return voluntarios.insert_one(documento).inserted_id


def eliminar(voluntario_id):
    voluntarios.delete_one({"_id": clave(voluntario_id)})
