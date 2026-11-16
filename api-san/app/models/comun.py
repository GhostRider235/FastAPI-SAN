from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation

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


class SaldoInsuficiente(Exception):
    """Restar dinero dejaría el valor por debajo de cero."""

    def __init__(self, disponible):
        super().__init__(f"Disponible: {disponible}")
        self.disponible = disponible


class CambioSimultaneo(Exception):
    """Otro proceso modificó el mismo valor varias veces seguidas; hay que reintentar."""


def dinero(valor):
    """Convierte lo guardado ("50000", 50000, None...) a Decimal, sin errores de coma flotante."""
    if valor is None or valor == "":
        return Decimal(0)
    try:
        return Decimal(str(valor))
    except InvalidOperation:
        return Decimal(0)


def texto_dinero(valor):
    """Decimal -> texto como lo guarda Spring ("50000", o "50.50" si hay decimales)."""
    valor = Decimal(valor)
    return str(int(valor)) if valor == valor.to_integral_value() else f"{valor:.2f}"


def mover_dinero(coleccion, doc_id, campo, delta, reintentos=5):
    """Suma `delta` (negativo = restar) a un campo de dinero sin pisar cambios simultáneos.

    Lee el valor y lo reemplaza solo si nadie lo cambió entre tanto (si cambió, reintenta).
    Devuelve el valor nuevo (Decimal) o None si el documento no existe. Lanza
    SaldoInsuficiente si quedaría negativo y CambioSimultaneo si agota los reintentos.
    """
    for _ in range(reintentos):
        doc = por_id(coleccion, doc_id)
        if doc is None:
            return None
        actual = doc.get(campo)
        nuevo = dinero(actual) + dinero(delta)
        if nuevo < 0:
            raise SaldoInsuficiente(dinero(actual))
        if coleccion.update_one({"_id": doc["_id"], campo: actual}, {"$set": {campo: texto_dinero(nuevo)}}).matched_count:
            return nuevo
    raise CambioSimultaneo()
