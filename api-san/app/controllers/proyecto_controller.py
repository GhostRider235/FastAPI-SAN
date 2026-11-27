from datetime import datetime

from fastapi import HTTPException

from app.config import seguridad as cfg
from app.controllers.fundacion_controller import _avance
from app.models import (
    donacion_model,
    fundacion_model,
    proyecto_model,
    usuario_model,
    voluntario_model,
)
from app.views import proyecto_view

# Estados en los que un voluntario cuenta dentro de `cantidadVoluntarios` de la fundación.
CONTADOS = {"ACTIVO", "PAUSADO", "COMPLETADO"}
# Proyectos que ya no aceptan voluntarios nuevos.
CERRADOS = {"TERMINADO", "FINALIZADO", "CANCELADO"}


def listar(usuario_id):
    """Catálogo general: todos los proyectos, marcando en cuáles participa el usuario."""
    proyectos = proyecto_model.todos()
    fundaciones = fundacion_model.resumen_por_id([p["fundacionId"] for p in proyectos if p.get("fundacionId")])
    mios = {
        p.get("proyectoId"): voluntario_model.normalizar_estado(p.get("estado"))
        for p in voluntario_model.por_usuario(usuario_id)
    }
    # Datos que la predicción de éxito (IA) usa por defecto para cada proyecto.
    voluntarios = voluntario_model.estados_por_proyecto()
    recaudado = donacion_model.recaudado_por_proyecto()
    lista = []
    for p in proyectos:
        pid = str(p["_id"])
        fundacion = fundaciones.get(p.get("fundacionId")) or {}
        lista.append(
            proyecto_view.catalogo_view(
                p,
                fundacion.get("nombre"),
                _avance(p),
                mios.get(pid),
                voluntarios=voluntarios.get(pid, 0),
                fondos_recaudados=recaudado.get(pid, 0),
                estado_fundacion=fundacion.get("estado"),
                sector_fundacion=fundacion.get("sector"),
            )
        )
    return lista


def asociarse(usuario, proyecto_id):
    """El voluntario pide unirse a un proyecto: queda PENDIENTE hasta que la fundación lo acepte."""
    if not usuario.tiene_rol(cfg.ROL_VOLUNTARIO):
        raise HTTPException(status_code=403, detail="Solo un voluntario puede asociarse a un proyecto")
    persona = usuario_model.buscar(usuario.id)
    if persona is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    proyecto = proyecto_model.buscar(proyecto_id)
    if proyecto is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if str(proyecto.get("estado") or "").upper() in CERRADOS:
        raise HTTPException(status_code=400, detail="El proyecto ya terminó y no acepta voluntarios")
    existente = voluntario_model.participacion(usuario.id, proyecto_id)
    if existente is not None:
        estado = voluntario_model.normalizar_estado(existente.get("estado"))
        if estado != "RECHAZADO":
            raise HTTPException(status_code=409, detail="Ya estás asociado a este proyecto")
        # Una solicitud rechazada se puede volver a pedir.
        voluntario_model.cambiar_estado(str(existente["_id"]), "PENDIENTE")
        return proyecto_view.asociacion_view(proyecto_id, "PENDIENTE")
    voluntario_model.crear({
        "usuarioId": usuario.id,
        "proyectoId": proyecto_id,
        "fundacionId": proyecto.get("fundacionId"),
        "fechaAsignacion": datetime.now(),
        "estado": "PENDIENTE",
        "comentario": "",
        # Datos de contacto que muestra Spring Boot en sus listas de voluntarios.
        "nombre": persona.get("nombre"),
        "email": persona.get("email"),
        "telefono": persona.get("telefono"),
    })
    return proyecto_view.asociacion_view(proyecto_id, "PENDIENTE")


def desasociarse(usuario, proyecto_id):
    """El voluntario deja el proyecto: se borra su participación."""
    existente = voluntario_model.participacion(usuario.id, proyecto_id)
    if existente is None:
        raise HTTPException(status_code=404, detail="No estás asociado a este proyecto")
    estado = voluntario_model.normalizar_estado(existente.get("estado"))
    fundacion_id = existente.get("fundacionId")
    voluntario_model.eliminar(str(existente["_id"]))
    # Si contaba como voluntario de la fundación, se descuenta.
    if estado in CONTADOS and fundacion_id and fundacion_model.buscar(fundacion_id) is not None:
        fundacion_model.sumar_voluntarios(fundacion_id, -1)
    return proyecto_view.asociacion_view(proyecto_id, None)
