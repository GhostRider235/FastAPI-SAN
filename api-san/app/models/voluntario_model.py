from app.config.database import proyectos, usuarios, voluntarios
from app.models.comun import clave

ESTADOS = ["ACTIVO", "PAUSADO", "COMPLETADO"]
# Estados en los que la persona cuenta como voluntario del proyecto y de la fundación.
CONTADOS = {"ACTIVO", "PAUSADO", "COMPLETADO"}

# Spring Boot guarda "Aprobado" cuando acepta a un voluntario: equivale a ACTIVO.
SINONIMOS = {
    "ACTIVO": ["ACTIVO", "APROBADO", "Aprobado", "Activo"],
    "PAUSADO": ["PAUSADO", "Pausado"],
    "COMPLETADO": ["COMPLETADO", "Completado"],
}

# Cómo se GUARDA cada estado en la base: con el vocabulario de Spring Boot para los que
# comparten las dos APIs (Spring compara "Pendiente", "Aprobado" y "Rechazado").
# PAUSADO y COMPLETADO solo existen en esta API y se guardan tal cual.
PARA_GUARDAR = {"PENDIENTE": "Pendiente", "ACTIVO": "Aprobado", "RECHAZADO": "Rechazado"}


def normalizar_estado(estado):
    """Devuelve el estado en el vocabulario de la API (PENDIENTE, ACTIVO, PAUSADO,
    COMPLETADO, RECHAZADO)."""
    e = str(estado or "").upper()
    return "ACTIVO" if e == "APROBADO" else e


def estado_guardado(estado):
    """Valor que se escribe en la base para un estado (ver PARA_GUARDAR)."""
    e = normalizar_estado(estado) or "PENDIENTE"
    return PARA_GUARDAR.get(e, e)


def _sincronizar_proyecto(proyecto_id, usuario_id, integrante):
    """Spring guarda en `proyectos.voluntariosIds` los usuarios que participan en el proyecto."""
    if proyecto_id and usuario_id:
        operacion = "$addToSet" if integrante else "$pull"
        proyectos.update_one({"_id": clave(proyecto_id)}, {operacion: {"voluntariosIds": str(usuario_id)}})


def _quitar_referencias(docs):
    """Al borrar participaciones se limpian las listas de ids que mantiene Spring."""
    for d in docs:
        if d.get("usuarioId"):
            usuarios.update_one({"_id": clave(d["usuarioId"])}, {"$pull": {"voluntarioIds": str(d["_id"])}})
        _sincronizar_proyecto(d.get("proyectoId"), d.get("usuarioId"), False)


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
    doc = buscar(voluntario_id)
    voluntarios.update_one({"_id": clave(voluntario_id)}, {"$set": {"estado": estado_guardado(estado)}})
    if doc is not None:
        _sincronizar_proyecto(doc.get("proyectoId"), doc.get("usuarioId"), normalizar_estado(estado) in CONTADOS)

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
    docs = list(voluntarios.find({"usuarioId": usuario_id}))
    voluntarios.delete_many({"usuarioId": usuario_id})
    _quitar_referencias(docs)
    return len(docs)


def de_proyecto(proyecto_id):
    return list(voluntarios.find({"proyectoId": str(proyecto_id)}))


def eliminar_de_proyecto(proyecto_id):
    docs = list(voluntarios.find({"proyectoId": str(proyecto_id)}))
    voluntarios.delete_many({"proyectoId": str(proyecto_id)})
    _quitar_referencias(docs)
    return len(docs)


def eliminar_de_fundacion(fundacion_id):
    docs = list(voluntarios.find({"fundacionId": fundacion_id}))
    voluntarios.delete_many({"fundacionId": fundacion_id})
    _quitar_referencias(docs)
    return len(docs)

def participacion(usuario_id, proyecto_id):
    return voluntarios.find_one({"usuarioId": usuario_id, "proyectoId": proyecto_id})


def crear(documento):
    """Inserta una participación (estado en el formato de Spring) y actualiza las listas de ids."""
    documento = {**documento, "estado": estado_guardado(documento.get("estado"))}
    voluntario_id = voluntarios.insert_one(documento).inserted_id
    if documento.get("usuarioId"):
        usuarios.update_one({"_id": clave(documento["usuarioId"])}, {"$addToSet": {"voluntarioIds": str(voluntario_id)}})
    if normalizar_estado(documento["estado"]) in CONTADOS:
        _sincronizar_proyecto(documento.get("proyectoId"), documento.get("usuarioId"), True)
    return voluntario_id


def eliminar(voluntario_id):
    doc = buscar(voluntario_id)
    voluntarios.delete_one({"_id": clave(voluntario_id)})
    if doc is not None:
        _quitar_referencias([doc])
