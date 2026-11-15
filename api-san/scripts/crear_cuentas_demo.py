"""Crea (o recrea) una cuenta de demostración por rol y datos para probarlas.

Uso (desde api-san/):
    python -m scripts.crear_cuentas_demo            # usa DB_NAME del .env
    python -m scripts.crear_cuentas_demo --borrar   # elimina todo lo creado

Crea:
  - admin@san.com       (ADMIN)
  - fundacion@san.com   (FUNDACION de la fundación APROBADA con más voluntarios)
  - voluntario@san.com  (VOLUNTARIO, con 2 proyectos y horas)
  - 3 solicitudes PENDIENTES en esa fundación, para probar aceptar/rechazar

Las contraseñas se generan al azar y se muestran UNA vez por consola (no se guardan
en el repositorio). Todo lo creado lleva `seedDemo: true`, por eso --borrar es seguro.
"""

import argparse
import secrets
from datetime import datetime

from app import passwords
from app.config.database import db

CORREOS = ["admin@san.com", "fundacion@san.com", "voluntario@san.com"]


def borrar():
    for nombre in ("usuarios", "voluntarios", "horas"):
        n = db[nombre].delete_many({"seedDemo": True}).deleted_count
        print(f"{nombre}: {n} eliminados")


def clave():
    return "San-" + secrets.token_urlsafe(6) + "9"


def cuenta(email, nombre, rol, fundacion_id=None):
    if db.usuarios.find_one({"email": email, "seedDemo": {"$ne": True}}):
        raise SystemExit(f"{email} ya existe y no es de demostración; no se toca")
    db.usuarios.delete_many({"email": email, "seedDemo": True})
    pw = clave()
    doc = {"nombre": nombre, "email": email, "passwordHash": passwords.hashear(pw),
           "rol": rol, "creadoEn": datetime.now(), "seedDemo": True}
    if fundacion_id:
        doc["fundacionId"] = fundacion_id
    return str(db.usuarios.insert_one(doc).inserted_id), pw


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--borrar", action="store_true")
    if ap.parse_args().borrar:
        return borrar()

    candidatas = list(db.fundaciones.find({"estado": "APROBADA"}))
    if not candidatas:
        raise SystemExit("No hay fundaciones APROBADAS; ejecuta antes scripts.normalizar_registros")
    fund = max(candidatas, key=lambda f: db.voluntarios.count_documents(
        {"fundacionId": {"$in": [str(f["_id"]), f["_id"]]}}))
    fid = str(fund["_id"])
    proyectos = list(db.proyectos.find({"fundacionId": {"$in": [fid, fund["_id"]]}}).limit(2))
    if not proyectos:
        raise SystemExit("La fundación elegida no tiene proyectos")

    borrar()
    claves = {}
    _, claves["admin@san.com"] = cuenta("admin@san.com", "Administrador SAN", "ADMIN")
    _, claves["fundacion@san.com"] = cuenta("fundacion@san.com", "Equipo " + fund["nombre"], "FUNDACION", fid)
    vid, claves["voluntario@san.com"] = cuenta("voluntario@san.com", "Voluntario Demo", "VOLUNTARIO")

    ahora = datetime.now()
    for p in proyectos:
        db.voluntarios.insert_one({"usuarioId": vid, "proyectoId": str(p["_id"]), "fundacionId": fid,
                                   "fechaAsignacion": ahora, "estado": "ACTIVO",
                                   "comentario": "Demo", "seedDemo": True})
        for k, h in enumerate((4, 6, 5)):
            db.horas.insert_one({"usuarioId": vid, "proyectoId": str(p["_id"]), "horas": h,
                                 "fecha": datetime(ahora.year, max(1, ahora.month - k), 10), "seedDemo": True})

    ya = {str(v["usuarioId"]) for v in db.voluntarios.find({"fundacionId": {"$in": [fid, fund["_id"]]}})}
    candidatos = [u for u in db.usuarios.find({"rol": {"$in": ["USER", "VOLUNTARIO"]}, "seedDemo": {"$ne": True},
                                               "nombre": {"$exists": True}}).limit(100)
                  if str(u["_id"]) not in ya][:3]
    for u in candidatos:
        db.voluntarios.insert_one({"usuarioId": str(u["_id"]), "proyectoId": str(proyectos[0]["_id"]),
                                   "fundacionId": fid, "fechaAsignacion": ahora, "estado": "PENDIENTE",
                                   "comentario": "Quiero ayudar", "seedDemo": True})

    print(f"Base: {db.name} · fundación: {fund['nombre']} · solicitudes pendientes: {len(candidatos)}")
    print("Guarda estas contraseñas, no se vuelven a mostrar:")
    for correo, pw in claves.items():
        print(f"  {correo:22} {pw}")


if __name__ == "__main__":
    main()
