def _fecha(valor):
    return valor.date().isoformat() if hasattr(valor, "date") else None


def catalogo_view(
    proyecto,
    fundacion,
    avance,
    mi_estado=None,
    voluntarios=0,
    fondos_recaudados=0,
    estado_fundacion=None,
    sector_fundacion=None,
):
    """`miEstado` es el estado del usuario en el proyecto (PENDIENTE, ACTIVO...) o None si no está asociado."""
    return {
        "descripcion": proyecto.get("descripcion") or None,
        "fechaInicio": _fecha(proyecto.get("fechaInicio")),
        "fechaFin": _fecha(proyecto.get("fechaFin")),
        "recibirDonaciones": bool(proyecto.get("recibirDonaciones")),
        "voluntarios": voluntarios,
        "fondosRecaudados": fondos_recaudados,
        "estadoFundacion": estado_fundacion,
        "sectorFundacion": sector_fundacion,
        "id": str(proyecto["_id"]),
        "nombre": proyecto.get("nombre"),
        "fundacion": fundacion,
        "estado": proyecto.get("estado"),
        "avance": avance,
        "miEstado": mi_estado,
    }


def asociacion_view(proyecto_id, mi_estado):
    return {"proyectoId": proyecto_id, "miEstado": mi_estado}


def donacion_view(donacion_id, proyecto_id, monto, saldo):
    return {"id": str(donacion_id), "proyectoId": proyecto_id, "monto": monto, "saldo": saldo}
