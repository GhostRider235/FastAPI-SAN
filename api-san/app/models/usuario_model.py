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

def listar(texto="", limite=50, saltar=0):
    """(total, documentos) ordenados por nombre; `texto` filtra por nombre o correo."""
    filtro = {}
    if texto.strip():
        patron = {"$regex": re.escape(texto.strip()), "$options": "i"}
        filtro = {"$or": [{"nombre": patron}, {"email": patron}]}
    cursor = usuarios.find(filtro, {"contrasena": 0, "passwordHash": 0}).sort("nombre", 1)
    return usuarios.count_documents(filtro), list(cursor.skip(saltar).limit(limite))


def eliminar(usuario_id):
    usuarios.delete_one({"_id": clave(usuario_id)})
