"""Crea un usuario con cualquier rol (el registro público solo crea VOLUNTARIO).

Uso (desde api-san/):
    python -m scripts.crear_usuario --email admin@san.com --nombre Admin --rol ADMIN
    python -m scripts.crear_usuario --email f@san.com --nombre "Manos Unidas" --rol FUNDACION --fundacion ID

La contraseña se pide por consola (no queda en el historial).
"""

import argparse
import getpass
from datetime import datetime, timezone

from app import passwords
from app.models import usuario_model

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", required=True)
    ap.add_argument("--nombre", required=True)
    ap.add_argument("--rol", required=True, choices=["ADMIN", "FUNDACION", "VOLUNTARIO"])
    ap.add_argument("--fundacion", help="id de la fundación (obligatorio para FUNDACION)")
    a = ap.parse_args()
    if a.rol == "FUNDACION" and not a.fundacion:
        raise SystemExit("El rol FUNDACION necesita --fundacion")
    email = a.email.lower()
    if usuario_model.buscar_por_email(email):
        raise SystemExit("Ese correo ya existe")
    clave = getpass.getpass("Contraseña (mínimo 8 caracteres): ")
    if len(clave) < 8 or clave != getpass.getpass("Repite la contraseña: "):
        raise SystemExit("Contraseña muy corta o no coincide")
    id_ = usuario_model.crear({
        "nombre": a.nombre, "email": email, "passwordHash": passwords.hashear(clave),
        "rol": a.rol, "fundacionId": a.fundacion, "creadoEn": datetime.now(timezone.utc),
    })
    print(f"Usuario creado con id {id_}")
