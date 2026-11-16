from collections import defaultdict

from fastapi import HTTPException

from app.config.database import usuarios as usuarios_coleccion
from app.controllers.auth_controller import _rol
from app.controllers.fundacion_controller import _avance
from app.models import (
    fundacion_model,
    proyecto_model,
    recarga_model,
    usuario_model,
    voluntario_model,
)
from app.models.comun import (
    CambioSimultaneo,
    SaldoInsuficiente,
    dinero,
    mover_dinero,
    numero,
)
from app.views import admin_gestion_view as vista

# Estados en los que un voluntario cuenta dentro de `cantidadVoluntarios`.
CONTADOS = {"ACTIVO", "PAUSADO", "COMPLETADO"}


def usuarios(texto, limite, saltar):
    """Usuarios y voluntarios: cada usuario con los proyectos en los que participa."""
    total, docs = usuario_model.listar(texto, limite, saltar)
    participaciones = defaultdict(list)
    lista = voluntario_model.de_usuarios([str(d["_id"]) for d in docs])
    proyectos = proyecto_model.por_ids([p["proyectoId"] for p in lista if p.get("proyectoId")])
    fundaciones = fundacion_model.nombres_por_id([p["fundacionId"] for p in lista if p.get("fundacionId")])
    for p in lista:
        proyecto = proyectos.get(p.get("proyectoId"))
        participaciones[p.get("usuarioId")].append(
            vista.participacion_view(
                (proyecto or {}).get("nombre") or p.get("nombreProyecto"),
                fundaciones.get(p.get("fundacionId")),
                voluntario_model.normalizar_estado(p.get("estado")),
            )
        )
    items = [
        vista.usuario_view(d, _rol({**d, "rol": d.get("rol") or d.get("tipo")}), participaciones[str(d["_id"])])
        for d in docs
    ]
    return vista.usuarios_view(total, items)


def eliminar_usuario(usuario_id, admin_id):
    if usuario_id == admin_id:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propia cuenta")
    if usuario_model.buscar(usuario_id) is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    # Sus participaciones salen de la cuenta de la fundación (como al rechazarlo).
    for p in voluntario_model.por_usuario(usuario_id):
        if voluntario_model.normalizar_estado(p.get("estado")) in CONTADOS and p.get("fundacionId"):
            if fundacion_model.buscar(p["fundacionId"]) is not None:
                fundacion_model.sumar_voluntarios(p["fundacionId"], -1)
    participaciones = voluntario_model.eliminar_de_usuario(usuario_id)
    usuario_model.eliminar(usuario_id)
    return vista.eliminado_view(participacionesEliminadas=participaciones)


def fundaciones():
    """Todas las fundaciones con la lista de sus proyectos."""
    por_fundacion = defaultdict(list)
    for p in proyecto_model.todos():
        por_fundacion[p.get("fundacionId")].append(vista.proyecto_resumen_view(p, _avance(p)))
    return [
        vista.fundacion_view(f, numero(f.get("fondos")), por_fundacion[str(f["_id"])])
        for f in fundacion_model.todas()
    ]


def eliminar_fundacion(fundacion_id):
    if fundacion_model.buscar(fundacion_id) is None:
        raise HTTPException(status_code=404, detail="Fundación no encontrada")
    # Se van con ella sus proyectos y las participaciones de voluntarios en ellos.
    # Las donaciones se conservan: son historial de dinero de los donantes.
    proyectos = proyecto_model.eliminar_de_fundacion(fundacion_id)
    participaciones = voluntario_model.eliminar_de_fundacion(fundacion_id)
    fundacion_model.eliminar(fundacion_id)
    return vista.eliminado_view(proyectosEliminados=proyectos, participacionesEliminadas=participaciones)


def proyectos():
    """Todos los proyectos con toda su información."""
    lista = proyecto_model.todos()
    fundaciones_ = fundacion_model.nombres_por_id([p["fundacionId"] for p in lista if p.get("fundacionId")])
    voluntarios = voluntario_model.estados_por_proyecto()
    return [
        vista.proyecto_detalle_view(
            p, fundaciones_.get(p.get("fundacionId")), _avance(p), voluntarios.get(str(p["_id"]), 0)
        )
        for p in lista
    ]


def cambiar_estado_fundacion(fundacion_id, estado):
    """Aprueba, rechaza o deja pendiente a una fundación (solo APROBADA puede iniciar sesión)."""
    if fundacion_model.buscar(fundacion_id) is None:
        raise HTTPException(status_code=404, detail="Fundación no encontrada")
    fundacion_model.cambiar_estado(fundacion_id, estado)
    return vista.estado_view(fundacion_id, estado)


# Orden de la lista de recargas: primero las que esperan decisión.
_ORDEN_RECARGA = {"PENDIENTE": 0, "APROBADA": 1, "RECHAZADA": 2}


def recargas():
    """Todas las recargas con el usuario que las hizo (pendientes primero, luego las más nuevas)."""
    docs = recarga_model.todas()
    usuarios = usuario_model.por_ids([d["usuarioId"] for d in docs if d.get("usuarioId")])
    lista = [vista.recarga_view(d, usuarios.get(d.get("usuarioId")), numero(d.get("monto"))) for d in docs]
    return sorted(lista, key=lambda r: _ORDEN_RECARGA.get(r["estado"], 9))


def cambiar_estado_recarga(recarga_id, estado):
    """Aprueba, rechaza o deja pendiente una recarga.

    Las recargas hechas desde la app llevan la marca `acreditada`: al aprobarlas se suma su monto al
    saldo del usuario (una sola vez) y si luego se quita la aprobación se devuelve, siempre que el
    usuario no haya gastado ya ese saldo. Las recargas antiguas (sin la marca) no tocan el saldo."""
    recarga = recarga_model.buscar(recarga_id)
    if recarga is None:
        raise HTTPException(status_code=404, detail="Recarga no encontrada")
    acreditada = recarga.get("acreditada")
    if estado == "APROBADA" and acreditada is False:
        _mover_saldo_de_recarga(recarga, recarga_id, estado, desde=False, hacia=True, signo=1)
    elif estado != "APROBADA" and acreditada is True:
        _mover_saldo_de_recarga(recarga, recarga_id, estado, desde=True, hacia=False, signo=-1)
    else:
        recarga_model.cambiar_estado(recarga_id, estado)
    return vista.estado_view(recarga_id, estado)


def _mover_saldo_de_recarga(recarga, recarga_id, estado, desde, hacia, signo):
    usuario_id = recarga.get("usuarioId")
    if usuario_model.buscar(usuario_id) is None:
        raise HTTPException(status_code=409, detail="El usuario de esta recarga ya no existe")
    # Primero se cambia la marca (solo una petición puede ganar); después se mueve el dinero.
    if not recarga_model.cambiar_estado_y_acreditacion(recarga_id, estado, desde, hacia):
        return
    try:
        mover_dinero(usuarios_coleccion, usuario_id, "saldo", signo * dinero(recarga.get("monto")))
    except (SaldoInsuficiente, CambioSimultaneo) as e:
        recarga_model.cambiar_estado_y_acreditacion(recarga_id, str(recarga.get("estado") or "PENDIENTE").upper(), hacia, desde)
        if isinstance(e, SaldoInsuficiente):
            raise HTTPException(
                status_code=409, detail="El usuario ya usó este saldo: no se puede quitar la aprobación"
            ) from None
        raise HTTPException(status_code=409, detail="Hubo un cambio simultáneo; inténtalo de nuevo") from None
