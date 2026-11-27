from datetime import datetime, time

from fastapi import HTTPException

from app.models import (
    donacion_model,
    fundacion_model,
    proyecto_model,
    usuario_model,
    voluntario_model,
)
from app.models.comun import numero
from app.views import fundacion_view
from app.views.admin_view import estados_view

# Estados en los que un voluntario cuenta dentro de `cantidadVoluntarios` de la fundación.
CONTADOS = {"ACTIVO", "PAUSADO", "COMPLETADO"}
# Orden de la lista: primero las solicitudes por resolver.
ORDEN = {"PENDIENTE": 0, "ACTIVO": 1, "PAUSADO": 2, "COMPLETADO": 3, "RECHAZADO": 4}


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


def _textos_validos(datos):
    nombre = datos["nombre"].strip()
    descripcion = datos["descripcion"].strip()
    if len(nombre) < 2 or len(descripcion) < 10:
        raise HTTPException(status_code=422, detail="El nombre y la descripción no pueden estar vacíos")
    return nombre, descripcion


def _duracion(proyecto):
    """Días entre fechaInicio y fechaFin (campo `duracion` de Spring)."""
    return max(0, (proyecto["fechaFin"] - proyecto["fechaInicio"]).days)


def _proyecto_de(fundacion_id, proyecto_id):
    """El proyecto, solo si existe y es de esa fundación (si no, 404: no se revela si es de otra)."""
    _fundacion(fundacion_id)
    proyecto = proyecto_model.buscar(proyecto_id)
    if proyecto is None or str(proyecto.get("fundacionId")) != str(fundacion_id):
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return proyecto


def editar_proyecto(fundacion_id, proyecto_id, datos):
    """La fundación (o un ADMIN) edita un proyecto suyo. `estado` (ACTIVO, PAUSADO o TERMINADO) es opcional."""
    proyecto = _proyecto_de(fundacion_id, proyecto_id)
    nombre, descripcion = _textos_validos(datos)
    if proyecto_model.existe_nombre(fundacion_id, nombre, excepto=proyecto_id):
        raise HTTPException(status_code=409, detail="Ya tienes un proyecto con ese nombre")
    cambios = {
        "nombre": nombre,
        "descripcion": descripcion,
        "fechaInicio": datetime.combine(datos["fecha_inicio"], time.min),
        "fechaFin": datetime.combine(datos["fecha_fin"], time.min),
        "recibirDonaciones": bool(datos["recibir_donaciones"]),
    }
    cambios["duracion"] = _duracion(cambios)
    if datos.get("estado"):
        cambios["estado"] = datos["estado"]
    proyecto_model.actualizar(proyecto_id, cambios)
    proyecto.update(cambios)
    return fundacion_view.proyecto_creado_view(proyecto, _avance(proyecto))


def eliminar_proyecto(fundacion_id, proyecto_id):
    """Elimina un proyecto de la fundación y las participaciones de voluntarios en él.
    Las donaciones se conservan: son historial de dinero de los donantes."""
    _proyecto_de(fundacion_id, proyecto_id)
    participaciones = voluntario_model.de_proyecto(proyecto_id)
    contaban = sum(1 for p in participaciones if voluntario_model.normalizar_estado(p.get("estado")) in CONTADOS)
    voluntario_model.eliminar_de_proyecto(proyecto_id)
    proyecto_model.eliminar(proyecto_id)
    fundacion_model.quitar_id(fundacion_id, "proyectoIds", proyecto_id)
    if contaban:
        fundacion_model.sumar_voluntarios(fundacion_id, -contaban)
    return {"eliminado": True, "participacionesEliminadas": len(participaciones)}


def crear_proyecto(fundacion_id, datos):
    """La fundación (o un ADMIN) crea un proyecto ACTIVO. No puede repetir el nombre de otro suyo."""
    fundacion = _fundacion(fundacion_id)
    nombre, descripcion = _textos_validos(datos)
    if proyecto_model.existe_nombre(fundacion_id, nombre):
        raise HTTPException(status_code=409, detail="Ya tienes un proyecto con ese nombre")
    proyecto = {
        "nombre": nombre,
        "descripcion": descripcion,
        "fechaInicio": datetime.combine(datos["fecha_inicio"], time.min),
        "fechaFin": datetime.combine(datos["fecha_fin"], time.min),
        "fundacionId": fundacion_id,
        "recibirDonaciones": bool(datos["recibir_donaciones"]),
        "voluntariosIds": [],
        "estado": "ACTIVO",
        # Campos que guarda Spring Boot al crear un proyecto.
        "nombreFundacion": fundacion.get("nombre"),
        "creadoEn": datetime.now(),
    }
    proyecto["duracion"] = _duracion(proyecto)
    proyecto["_id"] = proyecto_model.crear(proyecto)
    fundacion_model.agregar_id(fundacion_id, "proyectoIds", proyecto["_id"])
    return fundacion_view.proyecto_creado_view(proyecto, _avance(proyecto))


def _vistas(docs):
    """Convierte participaciones en filas legibles (nombre, correo, proyecto, estado)."""
    usuarios = usuario_model.por_ids([d["usuarioId"] for d in docs if d.get("usuarioId")])
    proyectos_ = proyecto_model.por_ids([d["proyectoId"] for d in docs if d.get("proyectoId")])
    return [
        fundacion_view.voluntario_view(
            d,
            usuarios.get(d.get("usuarioId")),
            proyectos_.get(d.get("proyectoId")),
            voluntario_model.normalizar_estado(d.get("estado")),
        )
        for d in docs
    ]


def voluntarios(fundacion_id):
    """Todas las participaciones de voluntarios de la fundación (pendientes primero)."""
    _fundacion(fundacion_id)
    lista = _vistas(voluntario_model.de_fundacion(fundacion_id))
    return sorted(lista, key=lambda v: (ORDEN.get(v["estado"], 9), (v["nombre"] or "").lower()))


def cambiar_estado_voluntario(fundacion_id, voluntario_id, nuevo):
    """Acepta (ACTIVO) o rechaza (RECHAZADO) a un voluntario de esta fundación.

    Repetir la misma acción no cambia nada (es idempotente: un doble toque no
    suma dos veces). Al pasar a un estado "contado" sube `cantidadVoluntarios`
    y al salir de él baja, igual que hace el backend Spring Boot al aprobar.
    """
    _fundacion(fundacion_id)
    doc = voluntario_model.buscar(voluntario_id)
    # Un voluntario de otra fundación se trata como inexistente (no se revela que existe).
    if doc is None or str(doc.get("fundacionId")) != fundacion_id:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")
    actual = voluntario_model.normalizar_estado(doc.get("estado"))
    if actual != nuevo:
        voluntario_model.cambiar_estado(voluntario_id, nuevo)
        delta = (nuevo in CONTADOS) - (actual in CONTADOS)
        if delta:
            fundacion_model.sumar_voluntarios(fundacion_id, delta)
        doc = voluntario_model.buscar(voluntario_id)
    return _vistas([doc])[0]
