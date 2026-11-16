"""Crea (o recrea) una cuenta de demostración por rol y datos para probarlas.

Uso (desde api-san/):
    python -m scripts.crear_cuentas_demo            # usa DB_NAME del .env
    python -m scripts.crear_cuentas_demo --borrar   # elimina todo lo creado

Crea:
  - admin@san.com       (ADMIN)
  - fundacion@san.com   (FUNDACION de la fundación APROBADA con más voluntarios)
  - voluntario@san.com  (VOLUNTARIO, con 2 proyectos, horas y 3 recargas)
  - 3 solicitudes PENDIENTES en esa fundación, para probar aceptar/rechazar

Las contraseñas se generan al azar y se muestran UNA vez por consola (no se guardan
en el repositorio). Todo lo creado lleva `seedDemo: true`, por eso --borrar es seguro.
"""

import argparse
import secrets
from datetime import datetime, timedelta

from bson import ObjectId

from app import passwords
from app.config.database import db

CORREOS = ["admin@san.com", "fundacion@san.com", "voluntario@san.com"]


def borrar():
    for nombre in ("usuarios", "voluntarios", "horas", "recargas"):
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


def recargas_demo(usuario_id, ahora=None):
    """Tres recargas ficticias (una por estado) para probar la pestaña Recargas."""
    ahora = ahora or datetime.now()
    for dias, monto, estado, texto, pdf in (
        (30, "50000", "APROBADA", "Recarga por Nequi", "comprobante-demo.pdf"),
        (7, "120000", "PENDIENTE", "Recarga por transferencia", "comprobante-demo-2.pdf"),
        (2, "20000", "RECHAZADA", "Comprobante ilegible", None),
    ):
        doc = {"usuarioId": usuario_id, "monto": monto, "descripcion": texto, "tipoPago": "NEQUI",
               "fecha": ahora - timedelta(days=dias), "estado": estado, "seedDemo": True,
               "acreditada": estado == "APROBADA"}
        if pdf:
            doc["comprobantePdf"] = pdf
        db.recargas.insert_one(doc)
        if estado == "APROBADA":  # la aprobada ya está acreditada: el usuario demo parte con ese saldo
            db.usuarios.update_one({"_id": ObjectId(usuario_id)}, {"$set": {"saldo": monto}})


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

    recargas_demo(vid, ahora)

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
