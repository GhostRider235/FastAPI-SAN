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


def por_ids(ids):
    docs = proyectos.find({"_id": {"$in": [clave(i) for i in ids]}})
    return {str(d["_id"]): d for d in docs}

def eliminar_de_fundacion(fundacion_id):
    return proyectos.delete_many({"fundacionId": fundacion_id}).deleted_count

def buscar(proyecto_id):
    return por_id(proyectos, proyecto_id)
