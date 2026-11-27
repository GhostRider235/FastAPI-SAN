import re

from app.config.database import fundaciones
from app.models.comun import clave, nombres, numero, por_id

ESTADOS = ["APROBADA", "PENDIENTE", "RECHAZADA"]


def buscar(fundacion_id):
    return por_id(fundaciones, fundacion_id)


def crear(documento):
    """Inserta una fundación y devuelve su id."""
    return fundaciones.insert_one(documento).inserted_id


def buscar_por_correo(correo):
    """Las fundaciones del backend Spring Boot inician sesión con su `correo`."""
    return fundaciones.find_one({"correo": {"$regex": f"^{re.escape(correo.strip())}$", "$options": "i"}})


def sumar_voluntarios(fundacion_id, delta):
    """Ajusta `cantidadVoluntarios` (como hace Spring al aprobar a un voluntario)."""
    fundacion = buscar(fundacion_id)
    actual = int(numero(fundacion.get("cantidadVoluntarios")))
    fundaciones.update_one({"_id": fundacion["_id"]}, {"$set": {"cantidadVoluntarios": max(0, actual + delta)}})


def agregar_id(fundacion_id, campo, valor):
    """Añade un id a una lista de la fundación (proyectoIds o donacionIds), como hace Spring."""
    fundaciones.update_one({"_id": clave(fundacion_id)}, {"$addToSet": {campo: str(valor)}})


def quitar_id(fundacion_id, campo, valor):
    fundaciones.update_one({"_id": clave(fundacion_id)}, {"$pull": {campo: str(valor)}})


def nombres_por_id(ids):
    return nombres(fundaciones, ids)


def resumen_por_id(ids):
    """{id: {nombre, estado, sector}} de las fundaciones pedidas."""
    docs = fundaciones.find({"_id": {"$in": [clave(i) for i in ids]}}, {"nombre": 1, "estado": 1, "sector": 1})
    return {str(d["_id"]): d for d in docs}


def contar_por_estado():
    return {estado: fundaciones.count_documents({"estado": estado}) for estado in ESTADOS}


def fondos_por_fundacion():
    docs = fundaciones.find({}, {"nombre": 1, "fondos": 1})
    lista = [{"nombre": d["nombre"], "fondos": numero(d.get("fondos"))} for d in docs]
    return sorted(lista, key=lambda f: f["fondos"], reverse=True)

def todas():
    return list(fundaciones.find({}, {"contrasena": 0, "passwordHash": 0}).sort("nombre", 1))


def eliminar(fundacion_id):
    fundaciones.delete_one({"_id": clave(fundacion_id)})


def cambiar_estado(fundacion_id, estado):
    fundaciones.update_one({"_id": clave(fundacion_id)}, {"$set": {"estado": estado}})
