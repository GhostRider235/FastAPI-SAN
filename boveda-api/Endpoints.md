---
tags: [api, endpoints]
---
# Endpoints
Solo lectura. Docs en `/docs` y `/redoc`. Sin autenticación ([[Pendientes]]).

## Dashboard General — `/api/dashboard/admin`
| Ruta | Cálculo |
|---|---|
| `GET /resumen` | `fondosRecaudados` = suma de `Fundacion.fondos`; `donacionesTotales`; `fundacionesAprobadas`; `voluntariosActivos` = usuarios distintos con participación ACTIVO |
| `GET /donaciones-por-mes?meses=6` | suma de `monto` por mes `[{mes,total}]` |
| `GET /top-fundaciones?limit=5` | fundaciones por `fondos` desc |
| `GET /estado-fundaciones` | conteo APROBADA/PENDIENTE/RECHAZADA (siempre los tres) |

## Mi Fundación — `/api/dashboard/fundacion/{id}`
| Ruta | Cálculo |
|---|---|
| `/resumen` | fondos, donaciones recibidas, proyectos `EN_CURSO`, usuarios distintos inscritos |
| `/voluntarios-por-estado` | ACTIVO/PAUSADO/COMPLETADO |
| `/proyectos` | `id`, nombre, estado, `avance` = % de tiempo transcurrido entre `fechaInicio` y `fechaFin` (0..100), más `descripcion`, fechas y `recibirDonaciones` |

## Mi Actividad — `/api/dashboard/voluntario/{id}` (id = usuario)
| Ruta | Cálculo |
|---|---|
| `/resumen` | horas, proyectos activos, donaciones, fundaciones apoyadas (donó o participa), `estado` (ACTIVO > PAUSADO > COMPLETADO > SIN_ACTIVIDAD) |
| `/horas-por-mes?meses=6` | horas por mes |
| `/proyectos` | `id`, proyecto, fundación, rol (default "Voluntario") y `estado` de la participación |
| `/donaciones-recientes?limit=5` | fecha, monto, fundación |

## Catálogo de proyectos — `/api/proyectos` (cualquier usuario autenticado)
| Ruta | Cálculo |
|---|---|
| `POST /api/proyectos/{id}/asociarse` | el voluntario del token pide unirse: participación `PENDIENTE` (409 si ya está, 400 si el proyecto terminó, 403 si no es voluntario) |
| `DELETE /api/proyectos/{id}/asociarse` | deja el proyecto o cancela la solicitud; baja `cantidadVoluntarios` si contaba (404 si no estaba) |
| `GET /api/proyectos` | **todos** los proyectos de **todas** las fundaciones, ordenados por `nombre`: `nombre`, `fundacion` (nombre de la fundación o `null`), `estado`, `avance` (mismo % por fechas que Mi Fundación; 0 si faltan fechas), `miEstado`, `descripcion`, fechas, `recibirDonaciones` y, para la IA, `voluntarios`, `fondosRecaudados`, `estadoFundacion` y `sectorFundacion` |
| `POST /api/proyectos/{id}/donar` | el voluntario dona a un proyecto donde participa: descuenta saldo y suma fondos a la fundación (ver [[Recargas y donaciones]]) |

Lo usa la pestaña *Proyectos → Todos* de la app móvil. Código: `routes/proyecto_routes.py` → `controllers/proyecto_controller.py` → `models/proyecto_model.todos()` → `views/proyecto_view.py`. Se agregó porque un voluntario no puede leer `/dashboard/fundacion/{id}/proyectos` (403) y antes no había forma de listar todos. Prueba: `test_catalogo_de_proyectos`.

## Recargas del voluntario — `/api/recargas`
| Ruta | Qué hace |
|---|---|
| `GET /mias` | mis recargas, la más reciente primero |
| `POST /` | multipart: `monto`, `tipoPago`, `comprobante` (PDF/PNG/JPG, 5 MB); queda `PENDIENTE` |

Detalle y reglas en [[Recargas y donaciones]]. Pruebas: `tests/test_recargas_propias.py` y `tests/test_donar.py`.

## Gestión (admin) — `/api/admin` (solo ADMIN)
| Ruta | Qué hace |
|---|---|
| `GET /usuarios?q=&limit=50&skip=0` | `{total, items}`; cada usuario con `rol` y `participaciones` (proyecto, fundación, estado). Sin contraseñas. |
| `DELETE /usuarios/{id}` | borra usuario + sus participaciones; baja `cantidadVoluntarios`; 400 si es uno mismo |
| `GET /fundaciones` | fundaciones con lista de `proyectos` |
| `DELETE /fundaciones/{id}` | borra fundación + proyectos + participaciones; **conserva donaciones** |
| `PUT /fundaciones/{id}/estado` | `{estado: APROBADA/RECHAZADA/PENDIENTE}`; solo APROBADA puede iniciar sesión |
| `GET /recargas` | recargas con usuario, monto, forma de pago, fecha, estado; pendientes primero |
| `PUT /recargas/{id}/estado` | `{estado: APROBADA/RECHAZADA/PENDIENTE}`; **al aprobar una recarga con `acreditada: false` suma el monto al saldo** (una vez) y al quitar la aprobación lo devuelve si no se gastó (409) |
| `GET /proyectos` | proyectos con descripción, fechas, avance, donaciones y nº de voluntarios |

Código: `routes/admin_gestion_routes.py` → `controllers/admin_gestion_controller.py` → modelos (`listar`, `todas`, `eliminar*`) → `views/admin_gestion_view.py`. Pruebas: `tests/test_admin_gestion.py` (7). Las usa el menú del administrador de la app móvil.

## Predicción — `/api/prediccion` (no usa Mongo)
- `POST /exito-proyecto`: body pydantic (`categoriaProyecto`, `duracionDias>=1`, `voluntariosAsignados>=0`, `fondosAsignados>0`, `fondosRecaudados>=0`, `estadoFundacion`, `trimestreInicio`). Responde `exito`, `probabilidad`, `presupuestoCumplido`, `regla`.
- `GET /modelo`: algoritmo, tamaño, métricas. Ver [[Modelo J48]].

Códigos: 404 no existe, 422 parámetro inválido, 503 sin Mongo.

> [!info] Catálogo con `miEstado`
> `GET /api/proyectos` ahora devuelve `id` y `miEstado` (estado del usuario en cada proyecto, `null` si no participa). Asociarse crea la participación en `voluntarios` con `estado: PENDIENTE`; la fundación decide en *Voluntarios* (aceptar/rechazar). Código: `controllers/proyecto_controller.py` (`asociarse`, `desasociarse`).

## Registro de fundación — `POST /api/auth/register-fundacion` (público)
Cuerpo: `nombre`, `correo`, `password`, `descripcion`, `contacto`, `ubicacion`. Crea la fundación **PENDIENTE** (sin token); el login responde `403` hasta que un admin la apruebe con `PUT /api/admin/fundaciones/{id}/estado`. `409` si el correo ya es de un usuario o de una fundación (también ahora en `POST /api/auth/register`). Ver [[Seguridad JWT]]. Prueba: `tests/test_registro_fundacion.py`.

## Crear un proyecto — `POST /api/fundacion/{id}/proyectos` (ADMIN o la FUNDACION dueña)
Cuerpo: `nombre` (2–100), `descripcion` (10–1000), `fechaInicio` y `fechaFin` (`aaaa-mm-dd`, el fin no puede ser anterior al inicio) y `recibirDonaciones` (por defecto `true`). Crea el proyecto en estado `ACTIVO` (el que cuentan los dashboards), con `voluntariosIds` vacío. `201` con `{id, nombre, descripcion, estado, fechaInicio, fechaFin, recibirDonaciones, avance}`. `409` si la fundación ya tiene un proyecto con ese nombre (sin distinguir mayúsculas; otra fundación sí puede repetirlo), `403` si no es la dueña (ni admin), `404` si la fundación no existe, `422` si los datos no valen. Código: `gestion_fundacion_routes.py` → `fundacion_controller.crear_proyecto()` → `proyecto_model.crear()`. Pruebas: `tests/test_crear_proyecto.py` (14).

## Editar y eliminar proyectos — `/api/fundacion/{id}/proyectos/{proyecto_id}` (ADMIN o la FUNDACION dueña)
- `PUT`: mismos campos que crear + `estado` opcional (`ACTIVO`, `PAUSADO` o `TERMINADO`). `409` si el nombre es de otro proyecto de la fundación (el propio sí se puede conservar); `404` si el proyecto no existe **o es de otra fundación**; `422` datos inválidos. `TERMINADO` cierra el proyecto: `POST /api/proyectos/{id}/asociarse` responde `400` y no se puede donar.
- `DELETE`: borra el proyecto y las participaciones de voluntarios en él (baja `cantidadVoluntarios` por las que contaban: `ACTIVO`, `PAUSADO`, `COMPLETADO`); **las donaciones se conservan**. `{eliminado, participacionesEliminadas}`.
Código: `fundacion_controller.editar_proyecto()` y `eliminar_proyecto()`, `proyecto_model.actualizar()`/`eliminar()`, `voluntario_model.eliminar_de_proyecto()`. Pruebas: `tests/test_editar_eliminar_proyecto.py` (14).