def resumen_view(fondos, donaciones, fundaciones_aprobadas, voluntarios_activos):
    return {
        "fondosRecaudados": fondos,
        "donacionesTotales": donaciones,
        "fundacionesAprobadas": fundaciones_aprobadas,
        "voluntariosActivos": voluntarios_activos,
    }


def donaciones_por_mes_view(totales):
    return [{"mes": mes, "total": total} for mes, total in totales]


def estados_view(conteo):
    return [{"estado": estado, "cantidad": cantidad} for estado, cantidad in conteo.items()]
