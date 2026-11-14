from app.config.database import fundaciones
from app.models.comun import nombres, numero, por_id

ESTADOS = ["APROBADA", "PENDIENTE", "RECHAZADA"]


def buscar(fundacion_id):
    return por_id(fundaciones, fundacion_id)


def nombres_por_id(ids):
    return nombres(fundaciones, ids)


def contar_por_estado():
    return {estado: fundaciones.count_documents({"estado": estado}) for estado in ESTADOS}


def fondos_por_fundacion():
    docs = fundaciones.find({}, {"nombre": 1, "fondos": 1})
    lista = [{"nombre": d["nombre"], "fondos": numero(d.get("fondos"))} for d in docs]
    return sorted(lista, key=lambda f: f["fondos"], reverse=True)
