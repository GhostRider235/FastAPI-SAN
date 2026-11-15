import re

from app.config.database import usuarios
from app.models.comun import clave, por_id


def buscar(usuario_id):
    return por_id(usuarios, usuario_id)


def por_ids(ids):
    """{id: documento} con lo necesario para mostrar a una persona en una lista."""
    docs = usuarios.find({"_id": {"$in": [clave(i) for i in ids]}}, {"nombre": 1, "email": 1, "telefono": 1})
    return {str(d["_id"]): d for d in docs}


def buscar_por_email(email):
    """Sin distinguir mayúsculas: los usuarios de Spring pueden tener el correo
    escrito de otra forma que el que se teclea en el login."""
    return usuarios.find_one({"email": {"$regex": f"^{re.escape(email.strip())}$", "$options": "i"}})


def crear(documento):
    """Inserta el usuario. Lanza DuplicateKeyError si el correo ya existe."""
    usuarios.create_index("email", unique=True, partialFilterExpression={"email": {"$type": "string"}})
    return usuarios.insert_one(documento).inserted_id
