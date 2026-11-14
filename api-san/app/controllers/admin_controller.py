from app.models import donacion_model, fundacion_model, voluntario_model
from app.models.comun import numero
from app.views import admin_view


def resumen():
    fondos = sum(f["fondos"] for f in fundacion_model.fondos_por_fundacion())
    return admin_view.resumen_view(
        numero(fondos),
        donacion_model.contar(),
        fundacion_model.contar_por_estado()["APROBADA"],
        voluntario_model.usuarios_activos(),
    )


def donaciones_por_mes(meses):
    return admin_view.donaciones_por_mes_view(donacion_model.total_por_mes(meses))


def top_fundaciones(limit):
    return fundacion_model.fondos_por_fundacion()[:limit]


def estado_fundaciones():
    return admin_view.estados_view(fundacion_model.contar_por_estado())
