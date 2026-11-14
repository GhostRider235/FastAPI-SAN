from app.config.database import usuarios
from app.models.comun import por_id


def buscar(usuario_id):
    return por_id(usuarios, usuario_id)


def buscar_por_email(email):
    return usuarios.find_one({"email": email})


def crear(documento):
    """Inserta el usuario. Lanza DuplicateKeyError si el correo ya existe."""
    usuarios.create_index("email", unique=True, partialFilterExpression={"email": {"$type": "string"}})
    return usuarios.insert_one(documento).inserted_id
