---
tags: [tests]
---
# Pruebas
`cd api-san && pytest`
- `tests/conftest.py`: parchea `pymongo.MongoClient` con `mongomock` antes de importar `app`; la fixture `client` limpia las colecciones.
- `tests/test_api.py`: los 11 endpoints con datos de ejemplo más el catálogo `GET /api/proyectos` (voluntario permitido, sin token 401). `tests/test_admin_gestion.py`: gestión del admin (10 pruebas). `tests/test_asociarse.py`: asociarse y desasociarse (6 pruebas). `tests/test_recargas_propias.py` (6) y `tests/test_donar.py` (20): recargas con comprobante, aprobar acredita el saldo, donar y sus rechazos. `tests/test_registro_fundacion.py` (11): registro de fundación. `tests/test_crear_proyecto.py` (14): crear proyectos. `tests/test_editar_eliminar_proyecto.py` (14): editar y eliminar proyectos. Total: **148 pruebas**.
- `tests/test_modelo_j48.py`: pruebas del modelo, incluida la reproducción del árbol de Weka en `weather.numeric`.
Requiere `mongomock` y `pymongo` (`requirements-dev.txt`).
