def catalogo_view(proyecto, fundacion, avance, mi_estado=None):
    """`miEstado` es el estado del usuario en el proyecto (PENDIENTE, ACTIVO...) o None si no está asociado."""
    return {
        "id": str(proyecto["_id"]),
        "nombre": proyecto.get("nombre"),
        "fundacion": fundacion,
        "estado": proyecto.get("estado"),
        "avance": avance,
        "miEstado": mi_estado,
    }


def asociacion_view(proyecto_id, mi_estado):
    return {"proyectoId": proyecto_id, "miEstado": mi_estado}
