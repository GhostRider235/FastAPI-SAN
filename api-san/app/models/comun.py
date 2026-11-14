from collections import defaultdict
from datetime import datetime

from bson import ObjectId
from bson.errors import InvalidId


def clave(id):
    try:
        return ObjectId(id)
    except (InvalidId, TypeError):
        return id


def por_id(coleccion, id):
    return coleccion.find_one({"_id": clave(id)})


def nombres(coleccion, ids):
    docs = coleccion.find({"_id": {"$in": [clave(i) for i in ids]}}, {"nombre": 1})
    return {str(d["_id"]): d["nombre"] for d in docs}


def numero(valor):
    n = float(str(valor)) if valor is not None else 0.0
    return int(n) if n.is_integer() else n


def ultimos_meses(cantidad):
    hoy = datetime.now()
    indice = hoy.year * 12 + hoy.month - 1
    return [f"{i // 12}-{i % 12 + 1:02d}" for i in range(indice - cantidad + 1, indice + 1)]


def suma_por_mes(coleccion, filtro, campo, meses):
    claves = ultimos_meses(meses)
    desde = datetime.strptime(claves[0], "%Y-%m")
    totales = defaultdict(float)
    for doc in coleccion.find({**filtro, "fecha": {"$gte": desde}}, {"fecha": 1, campo: 1}):
        totales[doc["fecha"].strftime("%Y-%m")] += numero(doc.get(campo))
    return [(mes, numero(totales[mes])) for mes in claves]
