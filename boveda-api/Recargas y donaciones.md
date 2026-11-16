---
tags: [recargas, donaciones, saldo]
aliases: [Ciclo del dinero]
---
# Recargas y donaciones

El voluntario **recarga** saldo con un comprobante, el administrador **aprueba** y el voluntario **dona** a los proyectos en los que participa.

```mermaid
flowchart LR
    R["POST /api/recargas<br/>(multipart)"] -->|"PENDIENTE<br/>acreditada=false"| A["PUT /api/admin/recargas/id/estado<br/>APROBADA"]
    A -->|"saldo + monto<br/>(una sola vez)"| S[(usuarios.saldo)]
    S -->|"POST /api/proyectos/id/donar"| D["saldo - monto<br/>fundacion.fondos + monto<br/>donacion APROBADA"]
```

> [!info] Decisión
> Donar **descuenta saldo**. Por eso aprobar una recarga lo **acredita**; antes solo cambiaba su estado ([[Endpoints]]).

## Recargas
- `GET /api/recargas/mias`: solo las del usuario del token, la más reciente primero.
- `POST /api/recargas` (solo `VOLUNTARIO`): `monto` (1 a 10.000.000), `tipoPago` (`NEQUI`, `DAVIPLATA`, `TRANSFERENCIA`, `CONSIGNACION`), `comprobante` y `descripcion` opcional.
- El comprobante debe ser **PDF, PNG o JPG de hasta 5 MB**. El tipo se decide por los primeros bytes del archivo (un `.pdf` falso se rechaza con `422`) y el nombre guardado lo genera el servidor.
- Se guarda como `{usuarioId, monto, tipoPago, descripcion, fecha, estado: PENDIENTE, comprobantePdf, acreditada: false}`.

## Acreditar el saldo
- Aprobar una recarga con `acreditada: false` → `saldo + monto` y `acreditada: true`. Repetir la aprobación no suma otra vez (se cambia la marca primero, con una condición, y solo quien la cambia mueve el dinero).
- Quitar la aprobación → `saldo - monto`; si el usuario ya lo gastó, `409` y no cambia nada.
- Recargas **sin** la marca (de Spring o anteriores) no tocan el saldo.

## Donar
`POST /api/proyectos/{id}/donar` con `{"monto": 30000}`:

| Condición | Si no se cumple |
|---|---|
| Rol `VOLUNTARIO` | `403` |
| Participa en el proyecto (`ACTIVO`, `PAUSADO`, `COMPLETADO`) | `403` |
| El proyecto no terminó | `400` |
| El proyecto tiene `recibirDonaciones` | `400` |
| La fundación existe | `409` |
| Saldo suficiente | `409` |

Luego: descuenta el saldo → suma a `fundaciones.fondos` → crea la donación `APROBADA` (mismo formato de Spring). Si un paso falla, deshace los anteriores.

> [!tip] `mover_dinero()`
> Saldo y fondos están guardados como **texto**, así que no sirve `$inc`. `models/comun.mover_dinero()` lee el valor, calcula con `Decimal` y reemplaza **solo si nadie lo cambió entre tanto** (si cambió, reintenta hasta 5 veces). Evita perder dinero con dos peticiones simultáneas. Prueba: `test_mover_dinero_reintenta_si_otro_proceso_cambia_el_valor`.

> [!warning] Comprobantes
> `uploads/comprobantes/` es disco local: en Render gratis se pierde al redesplegar. Ver [[Pendientes]].

## Código
`routes/recarga_routes.py`, `controllers/recarga_controller.py`, `controllers/donacion_controller.py`, `views/recarga_view.py`, `models/recarga_model.py`, `models/comun.py`, `config/comprobantes.py`. Pruebas en `tests/test_recargas_propias.py` y `tests/test_donar.py` (ver [[Pruebas]]). Datos de prueba: `scripts/crear_cuentas_demo.py` ([[Configuracion y ejecucion]]).
