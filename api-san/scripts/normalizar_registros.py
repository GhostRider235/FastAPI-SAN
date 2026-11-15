"""Normaliza la base de datos para que la API (y Spring Boot) la entiendan.

La base mezcla dos formatos:
  - los documentos que creó Spring Boot: camelCase, `_id` ObjectId, fechas reales,
    estados en mayúscula (este es el formato "bueno", no se toca);
  - los datos de ejemplo generados: snake_case, `_id` de texto, fechas de texto,
    estados en minúscula, claves en texto plano y proyectos que no existen.

Qué hace (solo sobre los documentos generados; los de Spring no se modifican):
  usuarios      Los 50 generados son COPIAS de usuarios de Spring (mismo correo). Se
                fusionan: las referencias pasan al usuario de Spring y el duplicado se
                borra. (Con correos duplicados la API no podría crear su índice único
                y rechazaría todos los registros.) Si no hubiera gemelo, se convierte
                el usuario y su clave se guarda con BCrypt, nunca en texto plano.
  fundaciones   `_id` -> ObjectId, camelCase, estado activa/en_revision/inactiva ->
                APROBADA/PENDIENTE/RECHAZADA, `fondos` = suma de sus donaciones
                aprobadas y `cantidadVoluntarios` calculado.
  proyectos     Se CREAN los proyectos a los que apuntan los voluntarios generados
                (no existían), repartidos entre las fundaciones generadas.
  voluntarios   camelCase, `fundacionId` derivado del proyecto, estado en mayúscula.
  donaciones    camelCase, fecha real, estado APROBADA/PENDIENTE/RECHAZADA.
  horas         Colección nueva (la API la necesita) a partir de las horas de cada
                voluntario.

Uso (desde api-san/, con el entorno virtual activo):
    python -m scripts.normalizar_registros                      # solo muestra el plan
    python -m scripts.normalizar_registros --aplicar            # respalda y aplica
    python -m scripts.normalizar_registros --restaurar NOMBRE   # vuelve al respaldo
    python -m scripts.normalizar_registros --db otra_base ...   # por defecto DB_NAME

Es idempotente: si ya está normalizada no hace nada. Todo lo que crea o convierte
lleva `normalizado: true` y `origen: "MOCK"`.
"""

import argparse
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from bson import ObjectId
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

HEX24 = re.compile(r"^[0-9a-f]{24}$")
ESTADO_FUNDACION = {"activa": "APROBADA", "en_revision": "PENDIENTE", "inactiva": "RECHAZADA"}
ESTADO_DONACION = {"completada": "APROBADA", "pendiente": "PENDIENTE", "rechazada": "RECHAZADA"}
COLECCIONES = ["usuarios", "fundaciones", "proyectos", "voluntarios", "donaciones", "recargas", "horas"]


def fecha(texto):
    """Convierte texto ("2025-09-19" o "2026-02-23T22:58:27") en datetime; None si no se puede."""
    if not texto:
        return None
    if isinstance(texto, datetime):
        return texto
    for formato in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato)
        except ValueError:
            continue
    return None


def fecha_hora(texto, hora):
    return fecha(f"{texto} {hora}") if texto and hora else fecha(texto)


def bcrypt_java(clave):
    """BCrypt con el prefijo $2a$ que usa Java (Spring Security), 10 rondas."""
    import bcrypt

    return bcrypt.hashpw(clave.encode()[:72], bcrypt.gensalt(rounds=10, prefix=b"2a")).decode()


def planear(db):
    """Calcula (sin escribir) los documentos nuevos y los ids viejos a borrar."""
    gen = {c: list(db[c].find({"_id": {"$type": "string"}})) for c in ["usuarios", "fundaciones", "voluntarios", "donaciones"]}
    plan = {"borrar": {c: [d["_id"] for d in docs] for c, docs in gen.items()}, "nuevos": defaultdict(list), "resumen": Counter()}
    if not any(gen.values()):
        return plan
    for c, docs in gen.items():
        malos = [d["_id"] for d in docs if not HEX24.match(d["_id"])]
        if malos:
            raise SystemExit(f"Hay ids de texto que no son ObjectId válidos en {c}: {malos[:3]}")

    # --- usuarios: fusionar con su copia de Spring --------------------------------
    gemelos = {}
    for u in db.usuarios.find({"_id": {"$type": "objectId"}}, {"email": 1, "nombre": 1}):
        if u.get("email"):
            gemelos.setdefault(u["email"].strip().lower(), u)
    usuario = {}  # id viejo (texto) -> (id nuevo (texto), nombre, correo)
    for g in gen["usuarios"]:
        correo = (g.get("email") or "").strip().lower()
        gemelo = gemelos.get(correo)
        if gemelo:
            usuario[g["_id"]] = (str(gemelo["_id"]), gemelo.get("nombre") or g.get("nombre"), correo)
            plan["resumen"]["usuarios fusionados con su copia de Spring"] += 1
            continue
        clave = g.get("contrasena") or ""
        doc = {
            "_id": ObjectId(g["_id"]),
            "nombre": g.get("nombre"),
            "email": correo,
            "contrasena": clave if clave.startswith("$2") else bcrypt_java(clave) if clave else None,
            "rol": "USER",  # nunca ADMIN: el `tipo` original no otorga privilegios
            "saldo": "0",
            "telefono": g.get("telefono"),
            "ciudad": g.get("ciudad"),
            "activo": g.get("activo", True),
            "fechaRegistro": fecha(g.get("fecha_registro")),
            "tipoOriginal": g.get("tipo"),
            "normalizado": True,
            "origen": "MOCK",
        }
        plan["nuevos"]["usuarios"].append(doc)
        usuario[g["_id"]] = (g["_id"], doc["nombre"], correo)
        plan["resumen"]["usuarios convertidos (clave en texto plano -> BCrypt)"] += 1

    # --- fundaciones ---------------------------------------------------------------
    fundaciones = {}
    for f in gen["fundaciones"]:
        c, u = f.get("contacto") or {}, f.get("ubicacion") or {}
        doc = {
            "_id": ObjectId(f["_id"]),
            "nombre": f.get("nombre"),
            "descripcion": f.get("descripcion"),
            "correo": c.get("email"),
            "contacto": c.get("telefono"),
            "sitioWeb": c.get("sitio_web"),
            "ubicacion": ", ".join(x for x in (u.get("ciudad"), u.get("departamento"), u.get("pais")) if x),
            "direccion": u.get("direccion"),
            "sector": f.get("sector"),
            "fechaFundacion": fecha(f.get("fecha_fundacion")),
            "presupuestoAnual": f.get("presupuesto_anual"),
            "numeroEmpleados": f.get("numero_empleados"),
            "estado": ESTADO_FUNDACION.get(f.get("estado"), "PENDIENTE"),
            "fondos": "0",
            "cantidadVoluntarios": 0,
            "normalizado": True,
            "origen": "MOCK",
        }
        fundaciones[f["_id"]] = doc
        plan["nuevos"]["fundaciones"].append(doc)
    plan["resumen"]["fundaciones convertidas"] = len(fundaciones)

    # --- proyectos que faltan (los referencian los voluntarios) ---------------------
    por_proyecto = defaultdict(list)
    for v in gen["voluntarios"]:
        por_proyecto[v["proyecto_id"]].append(v)
    existentes = {str(p["_id"]) for p in db.proyectos.find({}, {"_id": 1})}
    ids_fundacion = sorted(fundaciones) or [str(f["_id"]) for f in db.fundaciones.find({"estado": "APROBADA"}, {"_id": 1})]
    proyecto_de = {}  # id proyecto -> id fundación
    proyectos_de_fundacion = defaultdict(list)
    for pid, vs in sorted(por_proyecto.items()):
        if pid in existentes:
            continue
        if not ids_fundacion:
            raise SystemExit("No hay fundaciones a las que asignar los proyectos")
        fid = ids_fundacion[int(pid, 16) % len(ids_fundacion)]
        fechas = [fecha(v.get("fecha_asignacion")) for v in vs if fecha(v.get("fecha_asignacion"))]
        terminado = all(str(v.get("estado")).lower() == "completado" for v in vs)
        nombre = vs[0].get("proyecto_nombre")
        doc = {
            "_id": ObjectId(pid),
            "nombre": nombre,
            "descripcion": f"Proyecto «{nombre}» (datos de ejemplo).",
            "fundacionId": fid,
            "estado": "TERMINADO" if terminado else "ACTIVO",
            "fechaInicio": min(fechas) - timedelta(days=7) if fechas else None,
            "fechaFin": max(fechas) + timedelta(days=30 if terminado else 120) if fechas else None,
            "recibirDonaciones": not terminado,
            "voluntariosIds": [],
            "normalizado": True,
            "origen": "MOCK",
        }
        plan["nuevos"]["proyectos"].append(doc)
        proyecto_de[pid] = fid
        proyectos_de_fundacion[fid].append(pid)
    plan["resumen"]["proyectos creados (no existían)"] = len(plan["nuevos"]["proyectos"])

    # --- voluntarios y horas --------------------------------------------------------
    activos_de = defaultdict(set)
    for v in gen["voluntarios"]:
        uid, nombre, correo = usuario.get(v["usuario_id"], (v["usuario_id"], v.get("usuario_nombre"), v.get("usuario_email")))
        estado = str(v.get("estado") or "").upper()
        fid = proyecto_de.get(v["proyecto_id"])
        doc = {
            "_id": ObjectId(v["_id"]),
            "usuarioId": uid,
            "proyectoId": v["proyecto_id"],
            "fundacionId": fid,
            "estado": estado,
            "rol": "Voluntario",
            "fechaAsignacion": fecha(v.get("fecha_asignacion")),
            "horasContribuidas": v.get("horas_contribuidas"),
            "habilidades": v.get("habilidades"),
            "calificacion": v.get("calificacion"),
            "comentario": v.get("comentarios_supervisor"),
            "certificadoCompletitud": v.get("certificado_completitud"),
            "nombreUsuario": nombre,
            "correoUsuario": correo,
            "nombreProyecto": v.get("proyecto_nombre"),
            "normalizado": True,
            "origen": "MOCK",
        }
        plan["nuevos"]["voluntarios"].append(doc)
        if estado != "RECHAZADO" and fid:
            activos_de[fid].add(uid)
        if v.get("horas_contribuidas"):
            plan["nuevos"]["horas"].append(
                {"usuarioId": uid, "proyectoId": v["proyecto_id"], "horas": v["horas_contribuidas"],
                 "fecha": doc["fechaAsignacion"], "normalizado": True, "origen": "MOCK"}
            )
    plan["resumen"]["voluntarios convertidos"] = len(plan["nuevos"]["voluntarios"])
    plan["resumen"]["registros de horas creados"] = len(plan["nuevos"]["horas"])

    # --- donaciones ------------------------------------------------------------------
    recaudado = defaultdict(float)
    for d in gen["donaciones"]:
        uid, nombre, correo = usuario.get(d["usuario_id"], (d["usuario_id"], d.get("donante_nombre"), d.get("donante_email")))
        fid = d["fundacion_id"]
        candidatos = sorted(proyectos_de_fundacion.get(fid, []))
        estado = ESTADO_DONACION.get(d.get("estado"), "PENDIENTE")
        monto = d.get("monto")
        doc = {
            "_id": ObjectId(d["_id"]),
            "usuarioId": uid,
            "fundacionId": fid,
            "proyectoId": candidatos[int(d["_id"], 16) % len(candidatos)] if candidatos else None,
            "monto": monto,
            "fecha": fecha_hora(d.get("fecha"), d.get("hora")),
            "estado": estado,
            "descripcion": d.get("descripcion"),
            "tipo": d.get("tipo"),
            "metodoPago": d.get("metodo_pago"),
            "comprobante": d.get("comprobante"),
            "certificadoGenerado": d.get("certificado_generado"),
            "observaciones": d.get("observaciones"),
            "nombreUsuario": nombre,
            "correoUsuario": correo,
            "nombreFundacion": (fundaciones.get(fid) or {}).get("nombre"),
            "normalizado": True,
            "origen": "MOCK",
        }
        plan["nuevos"]["donaciones"].append(doc)
        if estado == "APROBADA" and isinstance(monto, (int, float)):
            recaudado[fid] += monto
    plan["resumen"]["donaciones convertidas"] = len(plan["nuevos"]["donaciones"])

    for fid, doc in fundaciones.items():
        doc["fondos"] = f"{recaudado.get(fid, 0):.2f}"
        doc["cantidadVoluntarios"] = len(activos_de.get(fid, ()))
    return plan


def verificar(db):
    """Revisa la integridad de la base. Devuelve la lista de problemas."""
    problemas = []
    for c in ["usuarios", "fundaciones", "voluntarios", "donaciones", "proyectos"]:
        n = db[c].count_documents({"_id": {"$type": "string"}})
        if n:
            problemas.append(f"{c}: {n} documentos con _id de texto")
    correos = Counter((u.get("email") or "").strip().lower() for u in db.usuarios.find({}, {"email": 1}))
    duplicados = sum(1 for k, v in correos.items() if k and v > 1)
    if duplicados:
        problemas.append(f"usuarios: {duplicados} correos duplicados")
    usuarios = {str(u["_id"]) for u in db.usuarios.find({}, {"_id": 1})}
    fundaciones = {str(f["_id"]) for f in db.fundaciones.find({}, {"_id": 1})}
    proyectos = {str(p["_id"]) for p in db.proyectos.find({}, {"_id": 1})}
    for v in db.voluntarios.find({}, {"usuarioId": 1, "proyectoId": 1, "fundacionId": 1, "usuario_id": 1}):
        if "usuario_id" in v:
            problemas.append("voluntarios: aún hay documentos en snake_case")
            break
    huerfanos = Counter()
    for v in db.voluntarios.find({}, {"usuarioId": 1, "proyectoId": 1, "fundacionId": 1}):
        huerfanos["voluntarios sin usuario"] += v.get("usuarioId") not in usuarios
        huerfanos["voluntarios sin proyecto"] += v.get("proyectoId") not in proyectos
        huerfanos["voluntarios sin fundación"] += v.get("fundacionId") not in fundaciones
    for d in db.donaciones.find({}, {"usuarioId": 1, "fundacionId": 1, "proyectoId": 1}):
        huerfanos["donaciones sin usuario"] += d.get("usuarioId") not in usuarios
        huerfanos["donaciones sin fundación"] += d.get("fundacionId") not in fundaciones
        huerfanos["donaciones con proyecto inexistente"] += bool(d.get("proyectoId")) and d["proyectoId"] not in proyectos
    for p in db.proyectos.find({}, {"fundacionId": 1}):
        huerfanos["proyectos sin fundación"] += p.get("fundacionId") not in fundaciones
    problemas += [f"{k}: {v}" for k, v in huerfanos.items() if v]
    sin_clave_segura = db.usuarios.count_documents({"contrasena": {"$exists": True, "$not": re.compile(r"^\$2[aby]\$")}, "passwordHash": {"$exists": False}})
    if sin_clave_segura:
        problemas.append(f"usuarios: {sin_clave_segura} con clave que no es BCrypt (texto plano)")
    return problemas


def respaldar(cliente, db, destino):
    resp = cliente[destino]
    if destino in cliente.list_database_names():
        raise SystemExit(f"Ya existe una base llamada {destino}")
    for c in db.list_collection_names():
        docs = list(db[c].find())
        if docs:
            resp[c].insert_many(docs)
    return resp


def restaurar(cliente, db, origen):
    if origen not in cliente.list_database_names():
        raise SystemExit(f"No existe el respaldo {origen}")
    resp = cliente[origen]
    nombres = set(resp.list_collection_names())
    for c in nombres:
        db[c].drop()
        docs = list(resp[c].find())
        if docs:
            db[c].insert_many(docs)
    # Colecciones que creó la normalización y no estaban en el respaldo
    for c in set(db.list_collection_names()) - nombres:
        if c == "horas" and db[c].count_documents({"normalizado": {"$ne": True}}) == 0:
            db[c].drop()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=os.getenv("DB_NAME", "registros"))
    ap.add_argument("--aplicar", action="store_true", help="escribe los cambios (sin esto solo muestra el plan)")
    ap.add_argument("--restaurar", metavar="RESPALDO", help="restaura la base desde un respaldo")
    a = ap.parse_args()

    cliente = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=5000)
    if "mongodb.net" in os.getenv("MONGO_URI", "") and not os.getenv("PERMITIR_ATLAS"):
        raise SystemExit("La base es de la nube (Atlas). Define PERMITIR_ATLAS=1 si de verdad quieres normalizarla.")
    db = cliente[a.db]

    if a.restaurar:
        restaurar(cliente, db, a.restaurar)
        print(f"Base {a.db} restaurada desde {a.restaurar}.")
        return

    plan = planear(db)
    print(f"Base: {a.db}")
    if not plan["resumen"]:
        print("No hay datos generados sin normalizar.")
    else:
        print("Plan:")
        for k, v in plan["resumen"].items():
            print(f"  - {k}: {v}")
        borrar = sum(len(v) for v in plan["borrar"].values())
        print(f"  - documentos viejos que se reemplazan: {borrar}")

    if not a.aplicar:
        if plan["resumen"]:
            print("\n(No se escribió nada. Usa --aplicar para respaldar y aplicar.)")
    elif plan["resumen"]:
        destino = f"{a.db}_respaldo_{datetime.now():%Y%m%d_%H%M%S}"
        respaldar(cliente, db, destino)
        print(f"\nRespaldo creado: {destino}")
        for c, docs in plan["nuevos"].items():
            if docs:
                db[c].insert_many(docs)
        for c, ids in plan["borrar"].items():
            if ids:
                db[c].delete_many({"_id": {"$in": ids}})
        print("Cambios aplicados.")

    problemas = verificar(db)
    print("\nVerificación de integridad:", "sin problemas" if not problemas else "")
    for p in problemas:
        print("  ! " + p)
    sys.exit(1 if (problemas and a.aplicar) else 0)


if __name__ == "__main__":
    main()
