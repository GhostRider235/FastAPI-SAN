def resumen_view(fondos, donaciones, proyectos_activos, voluntarios):
    return {
        "fondosRecaudados": fondos,
        "donacionesRecibidas": donaciones,
        "proyectosActivos": proyectos_activos,
        "voluntariosInscritos": voluntarios,
    }


def proyecto_view(proyecto, avance):
    return {"nombre": proyecto["nombre"], "estado": proyecto.get("estado"), "avance": avance}
