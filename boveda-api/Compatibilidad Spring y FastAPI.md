---
tags: [mongo, spring, compatibilidad]
fecha: 2026-11-26
---
# Compatibilidad Spring Boot ↔ FastAPI

Las dos APIs (el backend **Spring Boot** `Social-Action-Network-SAN` y esta **API SAN** en FastAPI) leen y escriben **la misma base MongoDB** ([[Conexion Atlas]]). Para que ninguna rompa los datos de la otra se acordó un **contrato de datos**: qué colecciones, qué campos, con qué tipos y con qué valores. Si las dos lo respetan, cualquier documento creado por una funciona en la otra.

> [!warning] La regla más importante
> En Spring, `repository.save(entidad)` **reemplaza el documento completo**. Cualquier campo que exista en Mongo pero no esté declarado en la clase `@Document` **se borra** al guardar. Por eso las entidades de Spring declaran también los campos que solo usa FastAPI (aunque Spring no los use). Si FastAPI empieza a guardar un campo nuevo, **hay que agregarlo a la entidad de Spring**.

## 1. Colecciones y campos

Nombres en plural, iguales en las dos APIs (`@Document(collection = "...")`). Spring agrega un campo `_class`; FastAPI lo ignora.

| Colección | Campos compartidos | Solo los usa FastAPI (Spring los declara para no borrarlos) |
|---|---|---|
| `usuarios` | `nombre`, `email`, `tipo`, `telefono`, `fechaRegistro`, `contrasena`, `rol`, `saldo`, `voluntarioIds`, `donacionIds` | `passwordHash` (antiguo), `fundacionId`, `creadoEn`, `seedDemo` |
| `fundaciones` | `nombre`, `descripcion`, `contacto`, `correo`, `contrasena`, `ubicacion`, `fondos`, `cantidadVoluntarios`, `estado`, `rol`, `logo`, `proyectoIds`, `donacionIds` | `sector`, `passwordHash` (antiguo), `creadoEn` |
| `proyectos` | `nombre`, `descripcion`, `fechaInicio`, `fechaFin`, `fundacionId`, `recibirDonaciones`, `voluntariosIds`, `estado`, `nombreFundacion`, `duracion` | `creadoEn` |
| `voluntarios` | `usuarioId`, `proyectoId`, `fundacionId`, `fechaAsignacion`, `estado`, `comentario`, `nombre`, `email`, `telefono` | `seedDemo` |
| `donaciones` | `monto`, `fecha`, `descripcion`, `usuarioId`, `proyectoId`, `fundacionId`, `nombreUsuario`, `correoUsuario`, `telefonoUsuario`, `nombreFundacion`, `nombreProyecto`, `estado` | — (los `@DBRef` `usuario`, `fundacion`, `proyecto` solo los usa Spring) |
| `recargas` | `usuarioId`, `monto`, `descripcion`, `fecha`, `estado`, `comprobantePdf`, `tipoPago`, **`acreditada`** | `seedDemo` |
| `horas` | `usuarioId`, `proyectoId`, `horas` (número), `fecha` | `seedDemo` |

## 2. Tipos

| Dato | Cómo se guarda | Por qué |
|---|---|---|
| `_id` | `ObjectId` (Spring convierte su `String id` solo) | FastAPI busca por `_id` convirtiendo a ObjectId (`clave()` en `models/comun.py`) |
| Referencias (`usuarioId`, `proyectoId`, `fundacionId`, listas de ids) | **Texto** con el id | Las dos APIs comparan como texto |
| Dinero (`saldo`, `fondos`, `monto`) | **Texto** (`"25000"`), que es como Spring guarda `BigDecimal` | FastAPI lee texto o Decimal128 (`numero()`) y escribe texto |
| Fechas | Fecha de Mongo (`Date` en Java, `datetime` en Python) | FastAPI agrupa por mes y calcula el avance con fechas reales |
| `horas` | Número (`Double`, admite `4.5`) | FastAPI suma el campo `horas` |
| Correo (`email`, `correo`) | Minúsculas y **único entre usuarios y fundaciones** | El login de FastAPI busca primero en usuarios y luego en fundaciones |

## 3. Valores (vocabulario común)

La clase `modelo/Estados.java` (Spring) y `voluntario_model.py` / `seguridad.py` (FastAPI) concentran estos valores.

| Campo | Valores guardados | Notas |
|---|---|---|
| `fundaciones.estado`, `donaciones.estado`, `recargas.estado` | `APROBADA`, `PENDIENTE`, `RECHAZADA` | Siempre en mayúsculas. FastAPI solo suma las donaciones `APROBADA` |
| `proyectos.estado` | `ACTIVO`, `PAUSADO`, `TERMINADO` | FastAPI acepta también `EN_CURSO` como activo |
| `voluntarios.estado` | `Pendiente`, `Aprobado`, `Rechazado` (de Spring) y `PAUSADO`, `COMPLETADO` (solo FastAPI) | FastAPI **muestra** `Aprobado` como `ACTIVO`, pero **guarda** el valor de Spring |
| `usuarios.rol` | `ADMIN` o `USER` | FastAPI trata `USER` (y cualquier rol desconocido) como `VOLUNTARIO`; nunca como admin |
| `fundaciones.rol` | `FUNDACION` | Si falta, Spring ahora asume `FUNDACION` (antes daba error al iniciar sesión) |
| `recargas.tipoPago` | `NEQUI`, `DAVIPLATA`, `TRANSFERENCIA`, `CONSIGNACION` | Los mismos que valida FastAPI |

## 4. Contraseñas

- Formato único: **BCrypt `$2a$10$...` en `contrasena`** (el de `BCryptPasswordEncoder` de Spring). FastAPI lo crea con `passwords.hashear_bcrypt()` y lo verifica; Spring lo verifica igual. Una cuenta registrada en cualquiera de las dos APIs inicia sesión en la otra.
- Cuentas antiguas de FastAPI con `passwordHash` (scrypt): Spring no las puede verificar. **Al iniciar sesión por FastAPI se migran solas** a BCrypt en `contrasena` y se borra `passwordHash`.
- Datos de prueba con la clave en texto plano: ninguna de las dos APIs los acepta.

## 5. Relaciones que se mantienen al día

| Campo | Qué contiene | Quién lo actualiza |
|---|---|---|
| `proyectos.fundacionId` | Dueña del proyecto (**fuente de verdad**) | Ambas |
| `voluntarios.fundacionId`, `donaciones.fundacionId` | **Siempre** la fundación del proyecto | Ambas (antes la carga de Spring la elegía al azar) |
| `fundaciones.proyectoIds` | Ids de sus proyectos | Carga de Spring; FastAPI al crear/eliminar proyectos |
| `fundaciones.donacionIds`, `usuarios.donacionIds` | Ids de donaciones | Carga de Spring; FastAPI al donar |
| `usuarios.voluntarioIds` | Ids de sus participaciones (`voluntarios`) | Carga de Spring; FastAPI al asociarse/salir |
| `proyectos.voluntariosIds` | Ids de **usuarios** aprobados en el proyecto | Carga de Spring; FastAPI al aceptar/rechazar/salir |
| `fundaciones.cantidadVoluntarios` | Voluntarios en `Aprobado`, `PAUSADO` o `COMPLETADO` | Ambas |
| `fundaciones.fondos` | Suma de donaciones aprobadas | Ambas |
| `usuarios.saldo` | Recargas acreditadas − donaciones | Ambas |
| `recargas.acreditada` | `true` si el monto **ya se sumó** al saldo | Spring la marca al aprobar (`Recarga.setEstado`); FastAPI la usa para no acreditar dos veces |

## 6. Carga masiva desde Spring (`/api/data/**`)

`DataRestController` + `DataService` (Spring) reciben listas JSON desde Postman y guardan con este contrato. **Orden obligatorio**, porque cada paso usa lo anterior:

1. `POST /api/data/users/add`
2. `POST /api/data/foundation/add`
3. `POST /api/data/projects/add`
4. `POST /api/data/volunteers/add`
5. `POST /api/data/donations/add`
6. `POST /api/data/reloads/add`
7. `POST /api/data/hours/add`

Cada uno tiene su `GET .../get` y responde `{"mensaje", "insertados", "omitidos", "avisos"}`. Si falta un paso previo responde `400` con el motivo. Reglas que aplica:

- Ids del JSON que **no existen** → se elige uno al azar entre los existentes (y se avisa). `fundacionId` de voluntarios y donaciones siempre se toma del proyecto.
- Estados, roles y tipos de pago se **normalizan** (`activo` → `Aprobado`, `voluntario` → `USER`...).
- Correos repetidos o ya registrados (en usuarios **o** fundaciones) se omiten.
- Sin `contrasena` en el JSON se usa `123456` (solo para datos de prueba).
- Donaciones `APROBADA` suman a `fondos` (no descuentan saldo: son historial). Recargas `APROBADA` suman al `saldo` y quedan `acreditada: true`.
- `duracion` se calcula con las fechas; `cantidadVoluntarios` se calcula con los voluntarios reales.
- Proyecto con nombre repetido en la misma fundación → se omite (FastAPI no lo permite).

Ejemplo de cuerpo para `/api/data/projects/add`:

```json
[
  {"nombre": "Biblioteca comunitaria", "descripcion": "Libros y refuerzo escolar",
   "fechaInicio": "2026-02-01", "fechaFin": "2026-06-30", "recibirDonaciones": true,
   "estado": "ACTIVO", "fundacionId": "ID_DE_UNA_FUNDACION_O_VACIO"}
]
```

Ejemplo para `/api/data/hours/add` (sin ids: se asignan a un voluntario aprobado al azar):

```json
[ {"horas": 4, "fecha": "2026-10-10"}, {"horas": 2.5} ]
```

## 7. Reglas para no romper nada

1. **Campo nuevo en FastAPI → declararlo en la entidad de Spring** (si no, el próximo `save()` de Spring lo borra).
2. **Estados y roles solo con los valores de la tabla 3.** No inventar `Activo`, `aprobada`, `VOLUNTARIO` guardado, etc.
3. **Dinero como texto** y **referencias como texto**; nunca `@DBRef` como única referencia (FastAPI no los lee).
4. **No borrar colecciones con las dos APIs funcionando**: hacer `mongodump` antes. Las colecciones se recrean solas al insertar, los datos no.
5. Al aprobar recargas en Spring, el saldo se suma una sola vez: `acreditada` lo garantiza. No editar ese campo a mano.
6. Las cuentas FUNDACION de la colección `usuarios` (`scripts/crear_cuentas_demo.py`, `crear_usuario --rol FUNDACION`) **solo sirven en FastAPI**; en Spring una fundación inicia sesión con su documento de `fundaciones`.
7. Comprobantes de recarga: FastAPI guarda el **archivo** en su disco y solo el nombre en `comprobantePdf`; Spring no puede abrirlo (ver [[Pendientes]]).

## 8. Dónde está cada cosa

| Lado | Archivos |
|---|---|
| Spring | `modelo/*.java` (entidades + `Estados.java`), `dto/data/*DataDTO.java`, `controllers/DataRestController.java`, `servicio/DataService.java` |
| FastAPI | `app/passwords.py` (BCrypt), `app/models/voluntario_model.py` (estados y listas), `app/controllers/auth_controller.py` (registro y migración), `fundacion_controller.py`, `proyecto_controller.py`, `donacion_controller.py` |
| Pruebas | `tests/test_compatibilidad_spring.py` (FastAPI lee documentos con la forma exacta de Spring y escribe en su formato) |

Verificado el 2026-11-26: Spring compila (`gradlew compileJava`) y FastAPI pasa 156 pruebas. La carga masiva de Spring **no se probó contra una base real**: probarla primero en una base de pruebas.

## Pendiente en Spring (fuera de modelos/DTOs/DataService)

- `SecurityConfig`: `/api/data/**` deja cargar datos a **cualquier usuario autenticado**; debería exigir `ADMIN`.
- `AdminController` y `RecargaController` no verifican si la recarga ya estaba aprobada antes de sumar el saldo.
- `FundacionRepository.findByCorreo` distingue mayúsculas: guardar siempre el correo en minúsculas.

Relacionado: [[Base de datos]], [[Recargas y donaciones]], [[Seguridad JWT]].

## Poblar la base con datos de prueba (`scripts/poblar_base.py`)

Alternativa a Mockaroo + `/api/data/**`: genera todo de una vez, con las relaciones y los campos derivados ya cuadrados (fondos = donaciones aprobadas, saldo = recargas acreditadas − donaciones, `cantidadVoluntarios`, listas de ids). Desde `api-san/`:

```powershell
python -m scripts.poblar_base --simular      # cuenta lo que crearía, sin escribir
python -m scripts.poblar_base                # 12 fundaciones, 120 usuarios (+ proyectos, voluntarios, horas, recargas, donaciones)
python -m scripts.poblar_base --borrar       # quita SOLO lo generado (datosPrueba: true)
```

- Solo inserta; nunca modifica ni borra datos reales. Todo lleva `datosPrueba: true` (declarado en las 7 entidades de Spring).
- Correos `@example.com` (dominio reservado). Una contraseña aleatoria para todas las cuentas, mostrada una sola vez, con BCrypt (sirve en Spring y FastAPI).
- Sectores = categorías del modelo J48 (`Educacion`, `Salud`, `Ambiente`, `Social`, `Cultura`).
- Probado en `tests/test_poblar_base.py` (coherencia de relaciones, dinero, marca y login en las dos formas).
