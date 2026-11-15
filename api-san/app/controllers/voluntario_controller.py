from fastapi import HTTPException

from app.models import (
    donacion_model,
    fundacion_model,
    horas_model,
    proyecto_model,
    usuario_model,
    voluntario_model,
)
from app.models.comun import numero
from app.views import voluntario_view


def _usuario(usuario_id):
    usuario = usuario_model.buscar(usuario_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return usuario


def _estado(participaciones):
    estados = {voluntario_model.normalizar_estado(p.get("estado")) for p in participaciones}
    for estado in voluntario_model.ESTADOS:
        if estado in estados:
            return estado
    return "SIN_ACTIVIDAD"


def resumen(usuario_id):
    _usuario(usuario_id)
    participaciones = voluntario_model.por_usuario(usuario_id)
    activos = {
        p["proyectoId"] for p in participaciones if voluntario_model.normalizar_estado(p.get("estado")) == "ACTIVO"
    }
    apoyadas = {p["fundacionId"] for p in participaciones if p.get("fundacionId")}
    apoyadas.update(donacion_model.fundaciones_de_usuario(usuario_id))
    return voluntario_view.resumen_view(
        horas_model.total(usuario_id),
        len(activos),
        donacion_model.contar({"usuarioId": usuario_id}),
        len(apoyadas),
        _estado(participaciones),
    )


def horas_por_mes(usuario_id, meses):
    _usuario(usuario_id)
    return voluntario_view.horas_por_mes_view(horas_model.por_mes(usuario_id, meses))


def proyectos(usuario_id):
    _usuario(usuario_id)
    participaciones = voluntario_model.por_usuario(usuario_id)
    proyectos = proyecto_model.por_ids([p["proyectoId"] for p in participaciones])
    fundaciones = fundacion_model.nombres_por_id([p["fundacionId"] for p in participaciones])
    return [
        voluntario_view.proyecto_view(
            proyectos[p["proyectoId"]]["nombre"],
            fundaciones.get(p["fundacionId"]),
            p.get("rol", "Voluntario"),
            p["proyectoId"],
            voluntario_model.normalizar_estado(p.get("estado")),
        )
        for p in participaciones
        if p["proyectoId"] in proyectos
    ]


def donaciones_recientes(usuario_id, limit):
    _usuario(usuario_id)
    donaciones = donacion_model.recientes(usuario_id, limit)
    fundaciones = fundacion_model.nombres_por_id([d["fundacionId"] for d in donaciones])
    return [
        voluntario_view.donacion_view(
            {**d, "monto": numero(d.get("monto"))}, fundaciones.get(d["fundacionId"])
        )
        for d in donaciones
    ]
