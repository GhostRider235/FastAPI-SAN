import secrets
import time
from datetime import datetime

from fastapi import HTTPException

from app.config import comprobantes as cfg
from app.config import seguridad as seg
from app.models import recarga_model, usuario_model
from app.views import recarga_view as vista


def mias(usuario_id):
    """Recargas del usuario autenticado (las más nuevas primero)."""
    return [vista.mi_recarga_view(r) for r in recarga_model.por_usuario(usuario_id)]


def _extension(contenido):
    """Extensión según los primeros bytes del archivo; None si no es PDF, PNG ni JPG."""
    for firma, extension in cfg.FIRMAS:
        if contenido.startswith(firma):
            return extension
    return None


def crear(usuario, monto, tipo_pago, descripcion, archivo):
    """Registra una recarga PENDIENTE con su comprobante (PDF, PNG o JPG de hasta 5 MB)."""
    if not usuario.tiene_rol(seg.ROL_VOLUNTARIO):
        raise HTTPException(status_code=403, detail="Solo un voluntario puede hacer recargas")
    if usuario_model.buscar(usuario.id) is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    if not 0 < monto <= cfg.MONTO_MAX:
        raise HTTPException(status_code=422, detail=f"El monto debe estar entre 1 y {cfg.MONTO_MAX}")
    tipo_pago = tipo_pago.strip().upper()
    if tipo_pago not in cfg.TIPOS_PAGO:
        raise HTTPException(status_code=422, detail=f"Tipo de pago inválido; usa uno de {cfg.TIPOS_PAGO}")

    # Se lee un byte de más para saber si se pasó del límite sin cargar archivos enormes.
    contenido = archivo.file.read(cfg.MAX_BYTES + 1)
    if not contenido:
        raise HTTPException(status_code=422, detail="El comprobante está vacío")
    if len(contenido) > cfg.MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"El comprobante pesa más de {cfg.MAX_BYTES // (1024 * 1024)} MB")
    extension = _extension(contenido)
    if extension is None:
        raise HTTPException(status_code=422, detail="El comprobante debe ser un PDF, PNG o JPG")

    # El nombre lo genera el servidor: el del cliente nunca se usa (evita rutas como ../../x).
    nombre = f"{int(time.time() * 1000)}_{secrets.token_hex(4)}.{extension}"
    cfg.CARPETA.mkdir(parents=True, exist_ok=True)
    (cfg.CARPETA / nombre).write_bytes(contenido)

    monto = int(monto) if float(monto).is_integer() else monto
    documento = {
        "usuarioId": usuario.id,
        "monto": str(monto),
        "tipoPago": tipo_pago,
        "descripcion": (descripcion or "").strip()[:200],
        "fecha": datetime.now(),
        "estado": "PENDIENTE",
        "comprobantePdf": nombre,
        # Aún no se ha sumado al saldo; al aprobarla el admin se acredita (una sola vez).
        "acreditada": False,
    }
    documento["_id"] = recarga_model.crear(documento)
    return vista.mi_recarga_view(documento)
