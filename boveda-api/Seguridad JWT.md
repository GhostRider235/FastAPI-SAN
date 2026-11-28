---
tags: [api, seguridad, jwt]
fecha: 2026-11-14
---
# Seguridad JWT
La API valida tokens JWT (HS256) con un secreto (`JWT_SECRET` en `.env`); pueden venir del login propio de la API o del backend Spring Boot. Guía completa: sección 8 del `README.md` en la raíz del repo.

- Núcleo: `app/security.py` (`usuario_actual`, `requiere_admin`, `requiere_fundacion`, `requiere_voluntario`), aplicado por router con `dependencies=[Depends(...)]` (ver [[Arquitectura]]).
- Config: `app/config/seguridad.py`. Tokens de prueba: `python -m scripts.generar_token --rol ADMIN`.
- Reglas: admin → solo ADMIN; fundación → ADMIN o FUNDACION con `fundacionId` igual; voluntario → ADMIN o `sub` igual al id; predicción → cualquier autenticado; `GET /` público. Ver [[Endpoints]].
- Errores: 401 token ausente/inválido/expirado, 403 sin permiso, 503 sin `JWT_SECRET`.
- Tests: `tests/test_seguridad.py` (16). Total 29 en verde.
- **Login propio** (`/api/auth`): `POST /register` (siempre crea VOLUNTARIO), `POST /register-fundacion` (crea una fundación `PENDIENTE` sin token; el login responde 403 hasta que el admin la apruebe; el correo no puede repetirse entre usuarios y fundaciones), `POST /login`, `GET /me`. Contraseñas con scrypt (`app/passwords.py`), usuarios en colección `usuarios` (`email`, `passwordHash`, `rol`, `fundacionId`). Admins/fundaciones: `python -m scripts.crear_usuario`. Bloqueo 429 tras 5 fallos (en memoria). Tests `tests/test_auth.py`; suite total 41 en verde.
- Pendiente: confirmar claims/roles reales de Spring, HTTPS, CORS ([[Pendientes]]).
- **Recargas y donaciones:** `GET /api/recargas/mias` filtra por el `sub` del token (nadie lee las recargas de otro); `POST /api/recargas` y `POST /api/proyectos/{id}/donar` exigen rol `VOLUNTARIO` y, para donar, participar en el proyecto y tener saldo. Los comprobantes se validan por contenido y el nombre guardado lo genera el servidor. Ver [[Recargas y donaciones]].
- **Contraseñas (2026-11-26):** se guardan en **BCrypt** (`$2a$10$` en `contrasena`, formato de Spring) para que una cuenta sirva en las dos APIs; las antiguas con `passwordHash` (scrypt) se migran a BCrypt al iniciar sesión. El rol del voluntario se guarda `USER` y en el token es `VOLUNTARIO`. Ver [[Compatibilidad Spring y FastAPI]].

## CORS
La API permite llamadas desde navegadores solo para `localhost`/`127.0.0.1` (desarrollo) y los orígenes de `CORS_ORIGINS`, **sin credenciales**: como el token viaja en la cabecera `Authorization` y no en cookies, otra página no puede usar la sesión de nadie. Detalle en [[Configuracion y ejecucion#CORS (app Flutter en el navegador)]].
