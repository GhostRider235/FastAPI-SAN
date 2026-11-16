from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.controllers import recarga_controller as controller
from app.security import Usuario, usuario_actual

# Cada usuario solo ve y crea sus propias recargas: el id sale del token, no de la URL.
router = APIRouter(prefix="/api/recargas", tags=["Recargas"])


@router.get("/mias")
def mias(usuario: Usuario = Depends(usuario_actual)):
    """Mis recargas de saldo (id, monto, tipoPago, fecha, estado, descripción, comprobante), las más recientes primero."""
    return controller.mias(usuario.id)


@router.post("", status_code=201)
def crear(
    monto: float = Form(...),
    tipo_pago: str = Form(..., alias="tipoPago"),
    descripcion: str = Form(""),
    comprobante: UploadFile = File(...),
    usuario: Usuario = Depends(usuario_actual),
):
    """Pide una recarga (multipart): `monto`, `tipoPago` (NEQUI, DAVIPLATA, TRANSFERENCIA, CONSIGNACION),
    `descripcion` opcional y `comprobante` (PDF, PNG o JPG de hasta 5 MB). Queda PENDIENTE hasta que el admin la apruebe."""
    return controller.crear(usuario, monto, tipo_pago, descripcion, comprobante)
