---
tags: [api, arquitectura]
---
# Arquitectura (MVC por capas)

```
Petición → routes → controllers → models → MongoDB
                        ↓
                      views → JSON
```

| Capa | Carpeta | Rol |
|---|---|---|
| Rutas | `app/routes/` | Define URL y parámetros (`admin`, `fundacion`, `voluntario`, `prediccion`). Sin lógica |
| Controladores | `app/controllers/` | Orquestan modelos y calculan (sumas, avance, estado) |
| Modelos | `app/models/` | Consultas pymongo, un archivo por colección + `comun.py` |
| Vistas | `app/views/` | Dan forma al JSON con los nombres que espera la app |
| Config | `app/config/database.py` | `MongoClient`, `db` y una variable por colección |

## main.py
- `FastAPI(title="API SAN - Social Action Network")`.
- `include_router` de auth, admin, admin_gestion, fundacion, gestion_fundacion, voluntario, prediccion, proyecto y recarga.
- Handler de `pymongo.errors.ConnectionFailure` → HTTP **503**.
- `GET /` → `{"api":"SAN","docs":"/docs"}`.
- Importa `pymongo` en la línea 3: por eso falta de pymongo rompe todo ([[Error ModuleNotFoundError pymongo]]).

## Utilidades en `models/comun.py`
- `clave(id)`: a `ObjectId` (si no es válido deja el texto).
- `por_id`, `nombres(coleccion, ids)` → dict id→nombre.
- `numero(valor)`: acepta texto/Decimal128/float → int o float (por `BigDecimal` de Spring).
- `dinero`, `texto_dinero` y `mover_dinero(coleccion, id, campo, delta)`: suman o restan saldo y fondos (guardados como texto) con `Decimal` y **comparando y reemplazando** para no pisar cambios simultáneos; lanzan `SaldoInsuficiente` o `CambioSimultaneo`. Ver [[Recargas y donaciones]].
- `ultimos_meses(n)`, `suma_por_mes(...)`: suma por mes `YYYY-MM`, rellena con 0. Usado por donaciones y horas.

Los 404 (fundación/usuario inexistente) salen de los controladores con `HTTPException`.
Ver [[Endpoints]], [[Base de datos]].
