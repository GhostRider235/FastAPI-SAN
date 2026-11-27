"""Hash de contraseñas.

- Formato actual (compartido con Spring Boot): BCrypt `$2a$10$...` en el campo
  `contrasena`. Lo crean y lo verifican las dos APIs, así una cuenta registrada en
  cualquiera de ellas puede iniciar sesión en la otra.
- Formato antiguo de esta API: scrypt en `passwordHash`
  (scrypt$N$r$p$sal_b64$hash_b64). Solo se verifica; al iniciar sesión se migra a BCrypt.
"""

import base64
import hashlib
import hmac
import secrets

import bcrypt

N, R, P = 2**14, 8, 1
LARGO = 32
PREFIJOS_BCRYPT = ("$2a$", "$2b$", "$2y$")


def _derivar(password, sal, n, r, p):
    return hashlib.scrypt(password.encode(), salt=sal, n=n, r=r, p=p, dklen=LARGO, maxmem=128 * 1024 * 1024)


def _b64(datos):
    return base64.b64encode(datos).decode()


def hashear(password):
    sal = secrets.token_bytes(16)
    return f"scrypt${N}${R}${P}${_b64(sal)}${_b64(_derivar(password, sal, N, R, P))}"


def verificar(password, guardado):
    try:
        _, n, r, p, sal, esperado = guardado.split("$")
        h = _derivar(password, base64.b64decode(sal), int(n), int(r), int(p))
        return hmac.compare_digest(h, base64.b64decode(esperado))
    except (ValueError, AttributeError):
        return False


def verificar_bcrypt(password, guardado):
    """Verifica un hash BCrypt, como los que guarda Spring Boot (`$2a$10$...`).

    BCrypt solo usa los primeros 72 bytes de la contraseña (igual que la
    implementación de Java); se recorta aquí porque la biblioteca de Python
    rechaza las más largas en vez de ignorar el resto.
    """
    try:
        return bcrypt.checkpw(password.encode()[:72], guardado.encode())
    except (ValueError, TypeError, AttributeError):
        return False


def hashear_bcrypt(password):
    """Hash BCrypt con el mismo formato que BCryptPasswordEncoder de Spring (`$2a$`, costo 10).

    Es el formato con que se guardan las contraseñas nuevas (campo `contrasena`)."""
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(rounds=10, prefix=b"2a")).decode()


def verificar_cuenta(password, cuenta):
    """Comprueba la contraseña de un documento de Mongo (usuario o fundación).

    - `passwordHash` (scrypt): cuentas creadas por esta API. Tiene prioridad.
    - `contrasena` con formato BCrypt: cuentas creadas por el backend Spring Boot.
      Se verifica **sin modificar el documento**: Spring sigue siendo la fuente
      de verdad, así un cambio de contraseña allá se respeta aquí.
    - Cualquier otro formato (por ejemplo texto plano) se rechaza.
    """
    if cuenta.get("passwordHash"):
        return verificar(password, cuenta["passwordHash"])
    heredada = cuenta.get("contrasena")
    if isinstance(heredada, str) and heredada.startswith(PREFIJOS_BCRYPT):
        return verificar_bcrypt(password, heredada)
    return False


# Hash de relleno: se verifica contra él cuando el correo no existe, para que
# login responda en un tiempo parecido y no delate qué correos están registrados.
HASH_FALSO = hashear(secrets.token_urlsafe(16))
HASH_FALSO_BCRYPT = hashear_bcrypt(secrets.token_urlsafe(16))
