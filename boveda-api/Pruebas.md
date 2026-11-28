---
tags: [tests]
---
# Pruebas
`cd api-san && pytest`
- `tests/conftest.py`: parchea `pymongo.MongoClient` con `mongomock` antes de importar `app`; la fixture `client` limpia las colecciones.
- `tests/test_api.py`: los 11 endpoints con datos de ejemplo más el catálogo `GET /api/proyectos` (voluntario permitido, sin token 401). `tests/test_admin_gestion.py`: gestión del admin (10 pruebas). `tests/test_asociarse.py`: asociarse y desasociarse (6 pruebas). `tests/test_recargas_propias.py` (6) y `tests/test_donar.py` (20): recargas con comprobante, aprobar acredita el saldo, donar y sus rechazos. `tests/test_registro_fundacion.py` (11): registro de fundación. `tests/test_crear_proyecto.py` (14): crear proyectos. `tests/test_editar_eliminar_proyecto.py` (14): editar y eliminar proyectos. `tests/test_compatibilidad_spring.py` (8): documentos con la forma de Spring y escritura en su formato ([[Compatibilidad Spring y FastAPI]]). `tests/test_poblar_base.py` (4): datos de prueba coherentes. `tests/test_cors.py` (9): CORS para la app en el navegador (localhost permitido, otros sitios rechazados). Total: **169 pruebas**.
- `tests/test_modelo_j48.py`: pruebas del modelo, incluida la reproducción del árbol de Weka en `weather.numeric`.
Requiere `mongomock` y `pymongo` (`requirements-dev.txt`).
- Desde el 2026-11-26 `api-san/tests/` y `api-san/scripts/` están en `api-san/.gitignore`: solo existen en local y no se suben a GitHub.
