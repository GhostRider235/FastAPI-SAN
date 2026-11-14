"""Genera un JWT de prueba para usar la API en desarrollo (sin pasar por /login).

Uso (desde api-san/):
    python -m scripts.generar_token --rol ADMIN
    python -m scripts.generar_token --rol FUNDACION --sub 123 --fundacion ID_FUNDACION
    python -m scripts.generar_token --rol VOLUNTARIO --sub ID_USUARIO --horas 2
"""

import argparse

from app.config import seguridad as cfg
from app.security import crear_token


def generar(sub, rol, fundacion=None, horas=1):
    return crear_token(sub, rol, fundacion, minutos=horas * 60)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rol", required=True, choices=["ADMIN", "FUNDACION", "VOLUNTARIO"])
    ap.add_argument("--sub", default="usuario-demo", help="id del usuario")
    ap.add_argument("--fundacion", help="id de la fundación (rol FUNDACION)")
    ap.add_argument("--horas", type=float, default=1, help="vigencia en horas")
    a = ap.parse_args()
    if not cfg.JWT_SECRET:
        raise SystemExit("Define JWT_SECRET en .env")
    print(generar(a.sub, a.rol, a.fundacion, a.horas))
