"""Autenticación JWT y autorización por rol para la API.

La API no emite tokens: valida los que genera el backend (Spring Boot) con un
secreto compartido. Cada endpoint declara qué rol necesita con una dependencia.
"""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import seguridad as cfg

_bearer = HTTPBearer(auto_error=False)


def crear_token(sub, rol, fundacion_id=None, minutos=None):
    ahora = datetime.now(timezone.utc)
    claims = {
        "sub": str(sub),
        cfg.CLAIM_ROL: rol,
        "iat": ahora,
        "exp": ahora + timedelta(minutes=minutos or cfg.JWT_EXPIRA_MINUTOS),
    }
    if fundacion_id:
        claims[cfg.CLAIM_FUNDACION] = str(fundacion_id)
    if cfg.JWT_ISSUER:
        claims["iss"] = cfg.JWT_ISSUER
    return jwt.encode(claims, cfg.JWT_SECRET, algorithm=cfg.JWT_ALGORITHM)


class Usuario:
    def __init__(self, id, roles, fundacion_id):
        self.id = id
        self.roles = roles
        self.fundacion_id = fundacion_id

    def tiene_rol(self, rol):
        return rol in self.roles


def _no_autenticado(detalle):
    return HTTPException(401, detalle, headers={"WWW-Authenticate": "Bearer"})


def _roles(claims):
    valor = claims.get(cfg.CLAIM_ROL) or claims.get("roles") or []
    if isinstance(valor, str):
        valor = [valor]
    return {str(r).upper().removeprefix("ROLE_") for r in valor}


def usuario_actual(credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer)):
    if not cfg.JWT_SECRET:
        raise HTTPException(503, "Autenticación no configurada (falta JWT_SECRET)")
    if credenciales is None:
        raise _no_autenticado("Falta el token de autenticación")
    try:
        claims = jwt.decode(
            credenciales.credentials,
            cfg.JWT_SECRET,
            algorithms=[cfg.JWT_ALGORITHM],  # lista fija: evita el ataque alg=none
            issuer=cfg.JWT_ISSUER,
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise _no_autenticado("El token expiró") from None
    except jwt.InvalidTokenError:
        raise _no_autenticado("Token inválido") from None
    fundacion = claims.get(cfg.CLAIM_FUNDACION)
    return Usuario(str(claims["sub"]), _roles(claims), str(fundacion) if fundacion else None)


def requiere_admin(usuario: Usuario = Depends(usuario_actual)):
    if not usuario.tiene_rol(cfg.ROL_ADMIN):
        raise HTTPException(403, "Se requiere rol ADMIN")
    return usuario


def requiere_fundacion(id: str, usuario: Usuario = Depends(usuario_actual)):
    """Un admin ve cualquier fundación; una fundación solo la suya."""
    if usuario.tiene_rol(cfg.ROL_ADMIN):
        return usuario
    if usuario.tiene_rol(cfg.ROL_FUNDACION) and usuario.fundacion_id == id:
        return usuario
    raise HTTPException(403, "No tienes acceso a esta fundación")


def requiere_voluntario(id: str, usuario: Usuario = Depends(usuario_actual)):
    """Un admin ve a cualquier usuario; los demás, solo sus propios datos."""
    if usuario.tiene_rol(cfg.ROL_ADMIN) or usuario.id == id:
        return usuario
    raise HTTPException(403, "Solo puedes ver tu propia actividad")
