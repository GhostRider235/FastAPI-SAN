from app.models.comun import numero


def _fecha(valor):
    return valor.date().isoformat() if hasattr(valor, "date") else None


def mi_recarga_view(recarga):
    """Una recarga vista por su dueño: sin datos de usuario."""
    return {
        "id": str(recarga["_id"]),
        "monto": numero(recarga.get("monto")),
        "tipoPago": recarga.get("tipoPago") or None,
        "descripcion": recarga.get("descripcion") or None,
        "fecha": _fecha(recarga.get("fecha")),
        "estado": str(recarga.get("estado") or "PENDIENTE").upper(),
        "comprobante": bool(recarga.get("comprobantePdf")),
    }
