from app.config.database import proyectos
from app.models.comun import clave

ESTADO_ACTIVO = "EN_CURSO"


def por_fundacion(fundacion_id):
    return list(proyectos.find({"fundacionId": fundacion_id}))


def contar_activos(fundacion_id):
    return proyectos.count_documents({"fundacionId": fundacion_id, "estado": ESTADO_ACTIVO})


def por_ids(ids):
    docs = proyectos.find({"_id": {"$in": [clave(i) for i in ids]}})
    return {str(d["_id"]): d for d in docs}
