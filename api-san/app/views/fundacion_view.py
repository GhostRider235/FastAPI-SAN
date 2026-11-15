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


def proyecto_view(proyecto, avance):
    return {"nombre": proyecto["nombre"], "estado": proyecto.get("estado"), "avance": avance}
