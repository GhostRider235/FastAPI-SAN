def _fecha(valor):
    return valor.date().isoformat() if hasattr(valor, "date") else None


def usuario_view(usuario, rol, participaciones):
    return {
        "id": str(usuario["_id"]),
        "nombre": usuario.get("nombre"),
        "email": usuario.get("email"),
        "telefono": usuario.get("telefono"),
        "rol": rol,
        "participaciones": participaciones,
    }


def participacion_view(proyecto, fundacion, estado):
    return {"proyecto": proyecto, "fundacion": fundacion, "estado": estado}


def usuarios_view(total, items):
    return {"total": total, "items": items}


def proyecto_resumen_view(proyecto, avance):
    return {
        "id": str(proyecto["_id"]),
        "nombre": proyecto.get("nombre"),
        "estado": proyecto.get("estado"),
        "avance": avance,
    }


def fundacion_view(fundacion, fondos, proyectos):
    return {
        "id": str(fundacion["_id"]),
        "nombre": fundacion.get("nombre"),
        "correo": fundacion.get("correo"),
        "ubicacion": fundacion.get("ubicacion"),
        "estado": fundacion.get("estado"),
        "fondos": fondos,
        "cantidadVoluntarios": fundacion.get("cantidadVoluntarios") or 0,
        "proyectos": proyectos,
    }


def proyecto_detalle_view(proyecto, fundacion, avance, voluntarios):
    return {
        "id": str(proyecto["_id"]),
        "nombre": proyecto.get("nombre"),
        "descripcion": proyecto.get("descripcion"),
        "estado": proyecto.get("estado"),
        "fundacion": fundacion,
        "fundacionId": proyecto.get("fundacionId"),
        "fechaInicio": _fecha(proyecto.get("fechaInicio")),
        "fechaFin": _fecha(proyecto.get("fechaFin")),
        "avance": avance,
        "recibirDonaciones": bool(proyecto.get("recibirDonaciones")),
        "voluntarios": voluntarios,
    }


def eliminado_view(**contadores):
    return {"eliminado": True, **contadores}


def estado_view(fundacion_id, estado):
    return {"id": str(fundacion_id), "estado": estado}


def recarga_view(recarga, usuario, monto):
    usuario = usuario or {}
    return {
        "id": str(recarga["_id"]),
        "usuarioId": recarga.get("usuarioId"),
        "usuario": usuario.get("nombre"),
        "email": usuario.get("email"),
        "monto": monto,
        "tipoPago": recarga.get("tipoPago") or None,
        "descripcion": recarga.get("descripcion") or None,
        "fecha": _fecha(recarga.get("fecha")),
        "estado": str(recarga.get("estado") or "PENDIENTE").upper(),
        "comprobante": bool(recarga.get("comprobantePdf")),
    }
