"""Hash de contraseñas con scrypt (biblioteca estándar, sin dependencias extra).

Formato guardado: scrypt$N$r$p$sal_b64$hash_b64. Los parámetros viajan con el
hash, así se pueden subir más adelante sin invalidar las contraseñas viejas.
"""

import base64
import hashlib
import hmac
import secrets

N, R, P = 2**14, 8, 1
LARGO = 32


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


# Hash de relleno: se verifica contra él cuando el correo no existe, para que
# login responda en un tiempo parecido y no delate qué correos están registrados.
HASH_FALSO = hashear(secrets.token_urlsafe(16))
