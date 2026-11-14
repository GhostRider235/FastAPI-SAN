def resumen_view(horas, proyectos_activos, donaciones, fundaciones, estado):
    return {
        "horasVoluntariado": horas,
        "proyectosActivos": proyectos_activos,
        "donacionesRealizadas": donaciones,
        "fundacionesApoyadas": fundaciones,
        "estado": estado,
    }


def horas_por_mes_view(totales):
    return [{"mes": mes, "horas": horas} for mes, horas in totales]


def proyecto_view(nombre, fundacion, rol):
    return {"nombre": nombre, "fundacion": fundacion, "rol": rol}


def donacion_view(donacion, fundacion):
    return {
        "fecha": donacion["fecha"].strftime("%Y-%m-%d"),
        "monto": donacion["monto"],
        "fundacion": fundacion,
    }
