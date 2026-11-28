"""CORS: qué páginas web pueden llamar a la API desde un navegador.

Solo afecta a navegadores (la app Flutter ejecutada con `flutter run -d chrome`
o publicada como web). La app de Android/iOS no usa CORS.

- CORS_ORIGINS: orígenes exactos permitidos, separados por coma
  (p. ej. "https://san-web.onrender.com,https://mi-dominio.com").
- CORS_PERMITIR_LOCALHOST: "true" (por defecto) permite http://localhost y
  http://127.0.0.1 en cualquier puerto, porque `flutter run -d chrome` usa un
  puerto distinto en cada ejecución. Ponlo en "false" si no quieres permitirlo.

El token viaja en la cabecera Authorization (no en cookies), así que no se
habilitan credenciales: ninguna página puede aprovechar la sesión de otra.
"""
import os

from dotenv import load_dotenv

load_dotenv()

CORS_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
CORS_PERMITIR_LOCALHOST = os.getenv("CORS_PERMITIR_LOCALHOST", "true").strip().lower() in ("1", "true", "si", "sí", "yes")

# http://localhost:12345, http://127.0.0.1:8080, http://localhost (sin puerto)
REGEX_LOCALHOST = r"^http://(localhost|127\.0\.0\.1)(:\d{1,5})?$"
CORS_ORIGIN_REGEX = REGEX_LOCALHOST if CORS_PERMITIR_LOCALHOST else None
