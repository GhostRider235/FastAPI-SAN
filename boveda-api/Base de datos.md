---
tags: [mongo, datos]
---
# Base de datos MongoDB
Nombre por defecto: `social_action_network` (`DB_NAME`). La base la comparten el backend Spring Boot y esta API: las dos leen y escriben. Formatos, estados y reglas para no romper datos: [[Compatibilidad Spring y FastAPI]].

| Variable | Colección | Campos usados |
|---|---|---|
| `fundaciones` | fundaciones | `nombre`, `fondos`, `estado` (APROBADA/PENDIENTE/RECHAZADA) |
| `proyectos` | proyectos | `nombre`, `estado` (`EN_CURSO`), `fundacionId`, `fechaInicio`, `fechaFin` |
| `usuarios` | usuarios | `email`, `contrasena` (BCrypt), `rol` (`ADMIN`/`USER`), **`saldo`** (texto, como Spring), `voluntarioIds`, `donacionIds` |
| `voluntarios` | voluntarios | `usuarioId`, `proyectoId`, `fundacionId`, `estado` (`Pendiente`/`Aprobado`/`Rechazado`/`PAUSADO`/`COMPLETADO`), `nombre`, `email`, `telefono` (un registro por usuario-proyecto) |
| `donaciones` | donaciones | `usuarioId`, `fundacionId`, `proyectoId`, `monto`, `fecha`, `estado` (la API crea `APROBADA`) |
| `recargas` | recargas | `usuarioId`, `monto`, `tipoPago`, `descripcion`, `fecha`, `estado`, `comprobantePdf`, `acreditada` (ver [[Recargas y donaciones]]) |
| `horas` | horas | `usuarioId`, `proyectoId`, `horas`, `fecha` (Date). **No existe en el modelo de Spring**, hay que crearla |

Notas:
- Si los nombres reales son singulares, se cambian solo en `app/config/database.py`; si no coinciden la API devuelve ceros/listas vacías sin error.
- Referencias (`fundacionId`, `usuarioId`…) se comparan como texto; `_id` se convierte a ObjectId.
- Si hubiera `@DBRef` habría que ajustar los filtros.
- Montos pueden venir como texto o Decimal128 → `numero()`.
- **Saldo y fondos se guardan como texto** y se modifican con `mover_dinero()` (comparar y reemplazar + `Decimal`), no con `$inc`.
Ver [[Arquitectura]].
