from app.config.database import horas
from app.models.comun import numero, suma_por_mes


def total(usuario_id):
    docs = horas.find({"usuarioId": usuario_id}, {"horas": 1})
    return numero(sum(numero(d.get("horas")) for d in docs))


def por_mes(usuario_id, meses):
    return suma_por_mes(horas, {"usuarioId": usuario_id}, "horas", meses)
