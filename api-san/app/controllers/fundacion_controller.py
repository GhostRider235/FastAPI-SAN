from datetime import datetime

from fastapi import HTTPException

from app.models import donacion_model, fundacion_model, proyecto_model, voluntario_model
from app.models.comun import numero
from app.views import fundacion_view
from app.views.admin_view import estados_view


def _fundacion(fundacion_id):
    fundacion = fundacion_model.buscar(fundacion_id)
    if fundacion is None:
        raise HTTPException(status_code=404, detail="Fundación no encontrada")
    return fundacion


def _avance(proyecto):
    inicio, fin = proyecto.get("fechaInicio"), proyecto.get("fechaFin")
    if not inicio or not fin or fin <= inicio:
        return 0
    transcurrido = (datetime.now() - inicio) / (fin - inicio)
    return round(min(max(transcurrido, 0), 1) * 100)


def resumen(fundacion_id):
    fundacion = _fundacion(fundacion_id)
    return fundacion_view.resumen_view(
        numero(fundacion.get("fondos")),
        donacion_model.contar({"fundacionId": fundacion_id}),
        proyecto_model.contar_activos(fundacion_id),
        voluntario_model.usuarios_inscritos(fundacion_id),
    )


def voluntarios_por_estado(fundacion_id):
    _fundacion(fundacion_id)
    return estados_view(voluntario_model.contar_por_estado(fundacion_id))


def proyectos(fundacion_id):
    _fundacion(fundacion_id)
    return [
        fundacion_view.proyecto_view(p, _avance(p))
        for p in proyecto_model.por_fundacion(fundacion_id)
    ]
