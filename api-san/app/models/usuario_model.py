from app.config.database import usuarios
from app.models.comun import por_id


def buscar(usuario_id):
    return por_id(usuarios, usuario_id)
