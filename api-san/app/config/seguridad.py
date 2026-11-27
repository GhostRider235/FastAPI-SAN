import os

from dotenv import load_dotenv

load_dotenv()

# Secreto compartido con el backend que emite los tokens (Spring Boot). Sin él la API rechaza todo.
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ISSUER = os.getenv("JWT_ISSUER") or None
JWT_EXPIRA_MINUTOS = int(os.getenv("JWT_EXPIRA_MINUTOS", "60"))

# Límite de intentos de login fallidos por correo + IP
LOGIN_MAX_INTENTOS = int(os.getenv("LOGIN_MAX_INTENTOS", "5"))
LOGIN_VENTANA_SEGUNDOS = int(os.getenv("LOGIN_VENTANA_SEGUNDOS", "900"))

# Nombres de los claims dentro del token
CLAIM_ROL = os.getenv("JWT_CLAIM_ROL", "rol")
CLAIM_FUNDACION = os.getenv("JWT_CLAIM_FUNDACION", "fundacionId")

# Valores de rol (se comparan sin distinguir mayúsculas ni el prefijo ROLE_ de Spring)
ROL_ADMIN = "ADMIN"
ROL_FUNDACION = "FUNDACION"
ROL_VOLUNTARIO = "VOLUNTARIO"

# Cómo se GUARDA el rol de un voluntario en la colección usuarios: "USER", el valor de
# Spring Boot (allí /usuario/** exige ROLE_USER). En los tokens de esta API sigue siendo VOLUNTARIO.
ROL_GUARDADO_VOLUNTARIO = "USER"
