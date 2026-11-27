import time
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app import passwords
from app.config import seguridad as cfg
from app.models import fundacion_model, usuario_model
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


def _rol(cuenta):
    """Normaliza el rol de un usuario.

    El backend Spring Boot guarda `USER` y `ADMIN`; esta API usa `VOLUNTARIO`,
    `ADMIN` y `FUNDACION`. Cualquier rol desconocido o ausente se trata como
    VOLUNTARIO (el de menos privilegios), nunca como administrador.
    """
    rol = str(cuenta.get("rol") or "").upper().removeprefix("ROLE_")
    if rol in ("ADMIN", "ADMINISTRADOR"):
        return cfg.ROL_ADMIN
    if rol == "FUNDACION":
        return cfg.ROL_FUNDACION
    return cfg.ROL_VOLUNTARIO


def _fundacion_como_usuario(fundacion):
    """Una fundación que inicia sesión se presenta como usuario con rol FUNDACION."""
    return {
        "_id": fundacion["_id"],
        "nombre": fundacion.get("nombre"),
        "email": fundacion.get("correo"),
        "rol": cfg.ROL_FUNDACION,
        "fundacionId": str(fundacion["_id"]),
    }


def _emitir(usuario):
    rol = _rol(usuario)
    token = crear_token(usuario["_id"], rol, usuario.get("fundacionId"))
    return auth_view.token_view(token, cfg.JWT_EXPIRA_MINUTOS, {**usuario, "rol": rol})


def _emitir_fundacion(fundacion):
    como_usuario = _fundacion_como_usuario(fundacion)
    token = crear_token(fundacion["_id"], cfg.ROL_FUNDACION, como_usuario["fundacionId"])
    return auth_view.token_view(token, cfg.JWT_EXPIRA_MINUTOS, como_usuario)


def registrar(datos):
    """Registro público: siempre crea un VOLUNTARIO. Los roles ADMIN y FUNDACION
    se asignan por otra vía (scripts/crear_usuario.py)."""
    email = datos["email"].lower()
    # También se revisan las fundaciones: el login busca primero entre los usuarios, así que un
    # voluntario con el correo de una fundación le quitaría el acceso a esa fundación.
    if usuario_model.buscar_por_email(email) or fundacion_model.buscar_por_correo(email):
        raise HTTPException(409, "Ese correo ya está registrado")
    ahora = datetime.now(timezone.utc)
    # Mismos campos y formatos que crea Spring Boot: la cuenta sirve en las dos APIs.
    usuario = {
        "nombre": datos["nombre"],
        "email": email,
        "contrasena": passwords.hashear_bcrypt(datos["password"]),
        "rol": cfg.ROL_GUARDADO_VOLUNTARIO,
        "saldo": "0",
        "fechaRegistro": ahora,
        "voluntarioIds": [],
        "donacionIds": [],
        "fundacionId": None,
        "creadoEn": ahora,
    }
    try:
        usuario["_id"] = usuario_model.crear(usuario)
    except DuplicateKeyError:
        raise HTTPException(409, "Ese correo ya está registrado") from None
    return _emitir(usuario)


def registrar_fundacion(datos):
    """Registro público de una fundación: queda PENDIENTE y **no recibe token**.

    Hasta que un administrador la apruebe (PUT /api/admin/fundaciones/{id}/estado)
    el login responde 403. El correo no puede repetirse entre usuarios y fundaciones."""
    correo = datos["correo"].lower()
    if usuario_model.buscar_por_email(correo) or fundacion_model.buscar_por_correo(correo):
        raise HTTPException(409, "Ese correo ya está registrado")
    fundacion = {
        "nombre": datos["nombre"].strip(),
        "correo": correo,
        "descripcion": datos["descripcion"].strip(),
        "contacto": datos["contacto"].strip(),
        "ubicacion": datos["ubicacion"].strip(),
        "fondos": "0",
        "cantidadVoluntarios": 0,
        "estado": "PENDIENTE",
        "rol": cfg.ROL_FUNDACION,
        "logo": None,
        "proyectoIds": [],
        "donacionIds": [],
        "contrasena": passwords.hashear_bcrypt(datos["password"]),
        "creadoEn": datetime.now(timezone.utc),
    }
    fundacion["_id"] = fundacion_model.crear(fundacion)
    return auth_view.registro_fundacion_view(fundacion)


def _buscar_cuenta(email):
    """Busca el correo primero entre los usuarios y después entre las fundaciones
    (las fundaciones del backend Spring Boot inician sesión con su `correo`)."""
    usuario = usuario_model.buscar_por_email(email)
    if usuario:
        return usuario, "usuario"
    fundacion = fundacion_model.buscar_por_correo(email)
    if fundacion:
        return fundacion, "fundacion"
    return None, None


def _migrar_a_bcrypt(cuenta, tipo, password):
    """Las cuentas antiguas de esta API guardaban scrypt en `passwordHash`, que Spring no sabe
    verificar. Tras un login correcto se guarda la misma contraseña en BCrypt (`contrasena`) y se
    borra `passwordHash`, así la cuenta también entra por Spring."""
    if not cuenta.get("passwordHash"):
        return
    coleccion = fundacion_model.fundaciones if tipo == "fundacion" else usuario_model.usuarios
    coleccion.update_one(
        {"_id": cuenta["_id"]},
        {"$set": {"contrasena": passwords.hashear_bcrypt(password)}, "$unset": {"passwordHash": ""}},
    )


def login(email, password, ip):
    email = email.strip().lower()
    clave = (email, ip)
    if _bloqueado(clave):
        raise HTTPException(429, "Demasiados intentos fallidos. Intenta más tarde")
    cuenta, tipo = _buscar_cuenta(email)
    # Si el correo no existe se verifica contra un hash falso para que el tiempo
    # de respuesta sea parecido y no delate qué correos están registrados.
    if cuenta:
        valida = passwords.verificar_cuenta(password, cuenta)
    else:
        valida = passwords.verificar_bcrypt(password, passwords.HASH_FALSO_BCRYPT)
    if not cuenta or not valida:
        _fallos[clave].append(time.monotonic())
        raise HTTPException(401, "Correo o contraseña incorrectos", headers={"WWW-Authenticate": "Bearer"})
    _fallos.pop(clave, None)
    _migrar_a_bcrypt(cuenta, tipo, password)
    if tipo == "fundacion":
        # Solo después de acreditar la contraseña se revela el estado de la fundación.
        if str(cuenta.get("estado") or "").upper() != "APROBADA":
            raise HTTPException(403, "Tu fundación aún no ha sido aprobada por un administrador")
        return _emitir_fundacion(cuenta)
    return _emitir(cuenta)


def perfil(usuario_id):
    usuario = usuario_model.buscar(usuario_id)
    if usuario is not None:
        return auth_view.usuario_view({**usuario, "rol": _rol(usuario)})
    fundacion = fundacion_model.buscar(usuario_id)
    if fundacion is not None:
        return auth_view.usuario_view(_fundacion_como_usuario(fundacion))
    raise HTTPException(404, "Usuario no encontrado")
