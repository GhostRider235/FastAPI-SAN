import os
from pathlib import Path

# Carpeta donde se guardan los comprobantes de recarga (no se versiona: ver .gitignore).
CARPETA = Path(os.getenv("COMPROBANTES_DIR") or Path(__file__).resolve().parents[2] / "uploads" / "comprobantes")

# Tamaño máximo de un comprobante (5 MB).
MAX_BYTES = int(os.getenv("COMPROBANTE_MAX_BYTES", str(5 * 1024 * 1024)))

# Monto máximo por recarga.
MONTO_MAX = int(os.getenv("RECARGA_MONTO_MAX", "10000000"))

# Formas de pago aceptadas.
TIPOS_PAGO = ["NEQUI", "DAVIPLATA", "TRANSFERENCIA", "CONSIGNACION"]

# Tipos de archivo aceptados, reconocidos por los primeros bytes (no por el nombre que envía el cliente).
FIRMAS = [
    (b"%PDF-", "pdf"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
]
