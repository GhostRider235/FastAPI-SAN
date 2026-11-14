from app.config.database import voluntarios

ESTADOS = ["ACTIVO", "PAUSADO", "COMPLETADO"]


def usuarios_activos():
    return len(voluntarios.distinct("usuarioId", {"estado": "ACTIVO"}))


def usuarios_inscritos(fundacion_id):
    return len(voluntarios.distinct("usuarioId", {"fundacionId": fundacion_id}))


def contar_por_estado(fundacion_id):
    return {
        estado: voluntarios.count_documents({"fundacionId": fundacion_id, "estado": estado})
        for estado in ESTADOS
    }


def por_usuario(usuario_id):
    return list(voluntarios.find({"usuarioId": usuario_id}))
