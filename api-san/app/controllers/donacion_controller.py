from contextlib import suppress
from datetime import datetime

from fastapi import HTTPException

from app.config import seguridad as seg
from app.config.database import fundaciones as fundaciones_coleccion
from app.config.database import usuarios as usuarios_coleccion
from app.controllers.proyecto_controller import CERRADOS
from app.models import (
    donacion_model,
    fundacion_model,
    proyecto_model,
    usuario_model,
    voluntario_model,
)
from app.models.comun import (
    CambioSimultaneo,
    SaldoInsuficiente,
    mover_dinero,
    numero,
    texto_dinero,
)
from app.views import proyecto_view

# Estados de participación que cuentan como "estar asociado" a un proyecto.
PARTICIPA = {"ACTIVO", "PAUSADO", "COMPLETADO"}


def donar(usuario, proyecto_id, monto):
    """El voluntario dona `monto` a un proyecto en el que participa: se descuenta de su saldo y se
    suma a los fondos de la fundación del proyecto."""
    if not usuario.tiene_rol(seg.ROL_VOLUNTARIO):
        raise HTTPException(status_code=403, detail="Solo un voluntario puede donar")
    donante = usuario_model.buscar(usuario.id)
    if donante is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    proyecto = proyecto_model.buscar(proyecto_id)
    if proyecto is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    participacion = voluntario_model.participacion(usuario.id, proyecto_id)
    if participacion is None or voluntario_model.normalizar_estado(participacion.get("estado")) not in PARTICIPA:
        raise HTTPException(status_code=403, detail="Solo puedes donar a los proyectos en los que participas")
    if str(proyecto.get("estado") or "").upper() in CERRADOS:
        raise HTTPException(status_code=400, detail="El proyecto ya terminó y no recibe donaciones")
    if not proyecto.get("recibirDonaciones"):
        raise HTTPException(status_code=400, detail="Este proyecto no recibe donaciones")
    fundacion = fundacion_model.buscar(proyecto.get("fundacionId"))
    if fundacion is None:
        raise HTTPException(status_code=409, detail="La fundación de este proyecto no existe")

    # 1) se descuenta el saldo; 2) se suman los fondos; 3) se registra. Si algo falla, se deshace lo anterior.
    try:
        saldo = mover_dinero(usuarios_coleccion, usuario.id, "saldo", -monto)
    except SaldoInsuficiente as e:
        raise HTTPException(
            status_code=409, detail=f"Saldo insuficiente: tienes ${texto_dinero(e.disponible)} y quieres donar ${monto}"
        ) from None
    except CambioSimultaneo:
        raise HTTPException(status_code=409, detail="Hubo un cambio simultáneo; inténtalo de nuevo") from None
    fondos_sumados = False
    try:
        mover_dinero(fundaciones_coleccion, fundacion["_id"], "fondos", monto)
        fondos_sumados = True
        donacion_id = donacion_model.crear({
            "monto": str(monto),
            "fecha": datetime.now(),
            "descripcion": "Donación desde la app",
            "usuarioId": usuario.id,
            "proyectoId": proyecto_id,
            "fundacionId": str(fundacion["_id"]),
            "nombreUsuario": donante.get("nombre"),
            "correoUsuario": donante.get("email"),
            "telefonoUsuario": donante.get("telefono"),
            "nombreFundacion": fundacion.get("nombre"),
            "nombreProyecto": proyecto.get("nombre"),
            "estado": "APROBADA",
        })
    except Exception:
        # Se deshace todo lo hecho; que falle un paso de la reversa no debe impedir devolver el saldo.
        if fondos_sumados:
            with suppress(Exception):
                mover_dinero(fundaciones_coleccion, fundacion["_id"], "fondos", -monto)
        mover_dinero(usuarios_coleccion, usuario.id, "saldo", monto)
        raise
    # Listas de ids que mantiene Spring Boot (no afectan al dinero: si fallan, la donación ya quedó).
    with suppress(Exception):
        usuarios_coleccion.update_one({"_id": donante["_id"]}, {"$addToSet": {"donacionIds": str(donacion_id)}})
        fundacion_model.agregar_id(fundacion["_id"], "donacionIds", donacion_id)
    return proyecto_view.donacion_view(donacion_id, proyecto_id, monto, numero(texto_dinero(saldo)))
