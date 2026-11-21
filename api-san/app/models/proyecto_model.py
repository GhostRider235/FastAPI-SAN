import re

from app.config.database import proyectos
from app.models.comun import clave, por_id

# El backend Spring Boot guarda ACTIVO; la guía de dashboards habla de EN_CURSO.
ESTADOS_ACTIVOS = ["EN_CURSO", "ACTIVO"]


def todos():
    return list(proyectos.find().sort("nombre", 1))


def por_fundacion(fundacion_id):
    return list(proyectos.find({"fundacionId": fundacion_id}))


def contar_activos(fundacion_id):
    return proyectos.count_documents({"fundacionId": fundacion_id, "estado": {"$in": ESTADOS_ACTIVOS}})


def crear(documento):
    """Inserta un proyecto y devuelve su id."""
    return proyectos.insert_one(documento).inserted_id


def existe_nombre(fundacion_id, nombre, excepto=None):
    """¿La fundación ya tiene un proyecto con ese nombre (sin distinguir mayúsculas)?
    `excepto` es el id de un proyecto que no cuenta (el que se está editando)."""
    patron = {"$regex": f"^{re.escape(nombre)}$", "$options": "i"}
    filtro = {"fundacionId": fundacion_id, "nombre": patron}
    if excepto is not None:
        filtro["_id"] = {"$ne": clave(excepto)}
    return proyectos.count_documents(filtro) > 0


def actualizar(proyecto_id, cambios):
    proyectos.update_one({"_id": clave(proyecto_id)}, {"$set": cambios})


def eliminar(proyecto_id):
    proyectos.delete_one({"_id": clave(proyecto_id)})


def por_ids(ids):
    docs = proyectos.find({"_id": {"$in": [clave(i) for i in ids]}})
    return {str(d["_id"]): d for d in docs}

def eliminar_de_fundacion(fundacion_id):
    return proyectos.delete_many({"fundacionId": fundacion_id}).deleted_count

def buscar(proyecto_id):
    return por_id(proyectos, proyecto_id)
