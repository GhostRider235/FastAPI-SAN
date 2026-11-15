def catalogo_view(proyecto, fundacion, avance):
    return {
        "nombre": proyecto.get("nombre"),
        "fundacion": fundacion,
        "estado": proyecto.get("estado"),
        "avance": avance,
    }
