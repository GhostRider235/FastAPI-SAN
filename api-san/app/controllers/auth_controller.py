import time
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app import passwords
from app.config import seguridad as cfg
from app.models import usuario_model
from app.security import crear_token
from app.views import auth_view

# Intentos fallidos recientes por (correo, ip). En memoria: se reinicia con el servidor
# y no se comparte entre procesos; con varios workers habría que usar Redis.
_fallos = defaultdict(list)


def _bloqueado(clave):
    ahora = time.monotonic()
    _fallos[clave] = [t for t in _fallos[clave] if ahora - t < cfg.LOGIN_VENTANA_SEGUNDOS]
    return len(_fallos[clave]) >= cfg.LOGIN_MAX_INTENTOS


def limpiar_intentos():
    _fallos.clear()


def _emitir(usuario):
    token = crear_token(usuario["_id"], usuario["rol"], usuario.get("fundacionId"))
    return auth_view.token_view(token, cfg.JWT_EXPIRA_MINUTOS, usuario)


def registrar(datos):
    """Registro público: siempre crea un VOLUNTARIO. Los roles ADMIN y FUNDACION
    se asignan por otra vía (scripts/crear_usuario.py)."""
    email = datos["email"].lower()
    if usuario_model.buscar_por_email(email):
        raise HTTPException(409, "Ese correo ya está registrado")
    usuario = {
        "nombre": datos["nombre"],
        "email": email,
        "passwordHash": passwords.hashear(datos["password"]),
        "rol": cfg.ROL_VOLUNTARIO,
        "fundacionId": None,
        "creadoEn": datetime.now(timezone.utc),
    }
    try:
        usuario["_id"] = usuario_model.crear(usuario)
    except DuplicateKeyError:
        raise HTTPException(409, "Ese correo ya está registrado") from None
    return _emitir(usuario)


def login(email, password, ip):
    email = email.lower()
    clave = (email, ip)
    if _bloqueado(clave):
        raise HTTPException(429, "Demasiados intentos fallidos. Intenta más tarde")
    usuario = usuario_model.buscar_por_email(email)
    hash_guardado = (usuario or {}).get("passwordHash") or passwords.HASH_FALSO
    valida = passwords.verificar(password, hash_guardado)
    if not usuario or not usuario.get("passwordHash") or not valida:
        _fallos[clave].append(time.monotonic())
        raise HTTPException(401, "Correo o contraseña incorrectos", headers={"WWW-Authenticate": "Bearer"})
    _fallos.pop(clave, None)
    return _emitir(usuario)


def perfil(usuario_id):
    usuario = usuario_model.buscar(usuario_id)
    if usuario is None:
        raise HTTPException(404, "Usuario no encontrado")
    return auth_view.usuario_view(usuario)
