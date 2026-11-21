def resumen_view(fondos, donaciones, proyectos_activos, voluntarios):
    return {
        "fondosRecaudados": fondos,
        "donacionesRecibidas": donaciones,
        "proyectosActivos": proyectos_activos,
        "voluntariosInscritos": voluntarios,
    }


def voluntario_view(participacion, usuario, proyecto, estado):
    """Una fila de la lista de voluntarios. Si el usuario o el proyecto no se
    encuentran se usan los datos copiados dentro de la participación."""
    usuario = usuario or {}
    fecha = participacion.get("fechaAsignacion")
    return {
        "id": str(participacion["_id"]),
        "usuarioId": participacion.get("usuarioId"),
        "nombre": usuario.get("nombre") or participacion.get("nombreUsuario") or "Voluntario",
        "email": usuario.get("email") or participacion.get("correoUsuario"),
        "telefono": usuario.get("telefono"),
        "proyecto": (proyecto or {}).get("nombre") or participacion.get("nombreProyecto"),
        "estado": estado,
        "fecha": fecha.date().isoformat() if hasattr(fecha, "date") else None,
    }


def _fecha(valor):
    return valor.date().isoformat() if hasattr(valor, "date") else None


def proyecto_creado_view(proyecto, avance):
    return {
        "id": str(proyecto["_id"]),
        "nombre": proyecto["nombre"],
        "descripcion": proyecto.get("descripcion"),
        "estado": proyecto.get("estado"),
        "fechaInicio": _fecha(proyecto.get("fechaInicio")),
        "fechaFin": _fecha(proyecto.get("fechaFin")),
        "recibirDonaciones": bool(proyecto.get("recibirDonaciones")),
        "avance": avance,
    }


def proyecto_view(proyecto, avance):
    # `id` y los datos de edición se suman a lo de siempre (nombre, estado, avance).
    return {
        "id": str(proyecto["_id"]),
        "nombre": proyecto["nombre"],
        "estado": proyecto.get("estado"),
        "avance": avance,
        "descripcion": proyecto.get("descripcion") or None,
        "fechaInicio": _fecha(proyecto.get("fechaInicio")),
        "fechaFin": _fecha(proyecto.get("fechaFin")),
        "recibirDonaciones": bool(proyecto.get("recibirDonaciones")),
    }
