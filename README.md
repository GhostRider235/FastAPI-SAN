# API SAN — Social Action Network

API en **FastAPI** + **MongoDB** que entrega a la app móvil los datos de tres dashboards (general, fundación y voluntario), predice si un proyecto será exitoso con un árbol de decisión **J48**, y protege todo con **JWT** (registro, login y roles).

Proyecto de aula — Ingeniería de Sistemas, semestre 8.

## Índice

1. [Qué hace la API](#1-qué-hace-la-api)
2. [Puesta en marcha](#2-puesta-en-marcha)
3. [Estructura del proyecto](#3-estructura-del-proyecto)
4. [Cómo se desarrolló, paso a paso](#4-cómo-se-desarrolló-paso-a-paso)
5. [Arquitectura y cómo viaja una petición](#5-arquitectura-y-cómo-viaja-una-petición)
6. [Endpoints y cálculos de los dashboards](#6-endpoints-y-cálculos-de-los-dashboards)
7. [Modelo de predicción J48](#7-modelo-de-predicción-j48)
8. [Seguridad: JWT, roles, registro y login](#8-seguridad-jwt-roles-registro-y-login)
9. [Pruebas](#9-pruebas)
10. [Cómo agregar un endpoint nuevo](#10-cómo-agregar-un-endpoint-nuevo)
11. [Solución de problemas](#11-solución-de-problemas)
12. [Pendientes y limitaciones](#12-pendientes-y-limitaciones)

---

## 1. Qué hace la API

| Función | Detalle |
|---|---|
| **Dashboards** | 11 endpoints `GET` que devuelven datos **ya calculados** para 3 pantallas de la app móvil. Solo leen de MongoDB: no crean ni modifican nada |
| **Recargas y donaciones** | El voluntario recarga saldo con un comprobante (`POST /api/recargas`), el administrador la aprueba (acredita el saldo) y el voluntario dona a los proyectos en los que participa (`POST /api/proyectos/{id}/donar`). Ver [Recargas, saldo y donaciones](#recargas-saldo-y-donaciones--apirecargas-y-donar) |
| **Predicción** | `POST /api/prediccion/exito-proyecto`: dice si un proyecto será exitoso (`SI`/`NO`), con probabilidad y la regla del árbol que se aplicó |
| **Autenticación** | `POST /api/auth/register` (voluntario), `POST /api/auth/register-fundacion` (solicitud de fundación, queda `PENDIENTE`), `POST /api/auth/login`, `GET /api/auth/me`. Emiten y validan JWT |
| **Autorización** | Cada endpoint exige un rol: el admin ve todo, una fundación solo la suya, un voluntario solo lo suyo |

Los datos viven en MongoDB (la base la llena el backend de Spring Boot del proyecto). La API Python es una capa de lectura y cálculo encima de esa base.

## 2. Puesta en marcha

Requisitos: Python 3.10 o superior (el devcontainer usa 3.12) y una base MongoDB (local o **MongoDB Atlas**, la que usa este proyecto). Los pasos para conectar Atlas están en [Conectar con MongoDB Atlas](#conectar-con-mongodb-atlas).

```powershell
cd api-san
python -m venv .venv                      # solo la primera vez
.venv\Scripts\Activate.ps1                # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt       # ojo: es "-r" y se escribe requirements (con i)
copy .env.example .env                    # Linux/macOS: cp .env.example .env
uvicorn main:app --reload
```

Documentación interactiva: <http://127.0.0.1:8000/docs> (Swagger) y <http://127.0.0.1:8000/redoc>.

### Variables de entorno (`api-san/.env`)

El `.env` está en `.gitignore`: las credenciales no se suben al repositorio. Después de editarlo, reinicia `uvicorn`.

| Variable | Defecto | Para qué |
|---|---|---|
| `MONGO_URI` | `mongodb://localhost:27017` | Cadena de conexión. Con **Atlas**: `mongodb+srv://USUARIO:PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority`. Local: `mongodb://localhost:27017`. Si la contraseña tiene `@ : / # ?`, codifícalos (`@` → `%40`, `:` → `%3A`, `/` → `%2F`, `#` → `%23`, `?` → `%3F`) |
| `DB_NAME` | `social_action_network` | Nombre exacto de la base dentro del cluster de Atlas |
| `JWT_SECRET` | *(vacío)* | **Obligatorio.** Secreto con el que se firman y validan los tokens. Sin él la API responde `503`. Genera uno con `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `JWT_ALGORITHM` | `HS256` | Algoritmo de firma |
| `JWT_ISSUER` | *(vacío)* | Si lo defines, el token debe traer ese emisor (`iss`) |
| `JWT_EXPIRA_MINUTOS` | `60` | Vigencia de los tokens que emite el login |
| `JWT_CLAIM_ROL` / `JWT_CLAIM_FUNDACION` | `rol` / `fundacionId` | Nombres de los claims del token |
| `LOGIN_MAX_INTENTOS` / `LOGIN_VENTANA_SEGUNDOS` | `5` / `900` | Bloqueo de login por intentos fallidos |
| `COMPROBANTES_DIR` | `api-san/uploads/comprobantes` | Carpeta donde se guardan los comprobantes de recarga (no se versiona) |
| `COMPROBANTE_MAX_BYTES` | `5242880` (5 MB) | Tamaño máximo de un comprobante |
| `RECARGA_MONTO_MAX` | `10000000` | Monto máximo por recarga y por donación |
| `CORS_ORIGINS` | *(vacío)* | Sitios web (orígenes exactos, separados por coma) que pueden llamar a la API desde un navegador, p. ej. `https://san-web.onrender.com` |
| `CORS_PERMITIR_LOCALHOST` | `true` | Permite `http://localhost` y `http://127.0.0.1` en cualquier puerto (la app Flutter con `flutter run -d chrome`). Ponlo en `false` si no lo necesitas |

### Conectar con MongoDB Atlas

La API no necesita cambios de código: `app/config/database.py` lee `MONGO_URI` y `DB_NAME` del entorno, así que conectar una base distinta es solo configuración. Los nombres exactos de los botones pueden variar un poco en el panel de Atlas.

> **Historial:** el proyecto probó primero el add-on de MongoDB de Clever Cloud, pero este corre **MongoDB 4.0.3**, que las versiones actuales de `pymongo` y de MongoDB Compass ya no soportan. Se pasó a Atlas (servidor siempre actual) para evitar fijar versiones antiguas del driver.

**1. Crear el cluster y el usuario.** En <https://cloud.mongodb.com> crea un proyecto y un cluster gratuito (M0). En **Database Access** crea un usuario de base de datos con contraseña (será el de la URI; no es tu cuenta de Atlas) y permisos de lectura y escritura.

**2. Permitir la conexión.** En **Network Access** agrega la IP desde la que se conecta la API. Para desarrollar, **Add current IP address**. Para un hosting sin IP fija (como Render gratis), `0.0.0.0/0` (cualquier IP): úsalo solo con una contraseña larga y aleatoria.

**3. Copiar la URI.** En **Database → Connect → Drivers** copia la cadena `mongodb+srv://USUARIO:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority` y reemplaza `<password>` por la contraseña real.

**4. Poner los datos en `api-san/.env`** (el archivo no se sube a git):

```env
MONGO_URI=mongodb+srv://USUARIO:PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
DB_NAME=NOMBRE_DE_LA_BASE
```

`DB_NAME` es el nombre de la base dentro del cluster (en Atlas se crea sola al escribir el primer documento; usa el mismo nombre que ya tengan tus datos). Si la contraseña tiene caracteres especiales (`@ : / # ?`), codifícalos como se indica en la tabla de arriba.

**5. Comprobar que conecta** (no imprime la URI ni la contraseña):

```powershell
cd api-san
.venv\Scripts\Activate.ps1
python -c "from app.config.database import client, db; client.admin.command('ping'); print('Conexión OK. Colecciones:', sorted(db.list_collection_names()))"
```

- `Conexión OK` con una lista de colecciones: todo bien.
- `ServerSelectionTimeoutError` (tarda unos 5 s): tu IP no está permitida en **Network Access**, o tu red bloquea la conexión. También puede ser un `mongodb+srv` que tu red no resuelve; prueba desde otra red.
- `Authentication failed`: usuario o contraseña equivocados, o caracteres especiales sin codificar.
- `Conexión OK` pero lista vacía: `DB_NAME` no es la base que tiene los datos, o la base aún está vacía.

**6. Revisar que las colecciones coinciden** con las que usa la API (`fundaciones`, `proyectos`, `usuarios`, `voluntarios`, `donaciones`, `horas`, `recargas`; ver sección 5). Si los datos vienen de otro origen y los nombres o formatos difieren, mira `scripts/normalizar_registros.py` en la sección de gestión de la base. Con datos incompatibles la API responde con ceros y listas vacías, sin error.

**7. Arrancar y probar la API:**

```powershell
uvicorn main:app --reload
curl http://127.0.0.1:8000/
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"admin@san.com\",\"password\":\"TU_CLAVE\"}"
```

Si el login responde `503` con "No se pudo conectar a la base de datos", la conexión falla (revisa el paso 5); si responde `503` por autenticación, falta `JWT_SECRET`. Si la base está vacía, crea cuentas con `python -m scripts.crear_usuario` o `python -m scripts.crear_cuentas_demo`.

**8. Al desplegar**, configura estas mismas variables en el panel de la plataforma donde corra la API (ver «Del `.env` a variables de entorno en el despliegue»); el `.env` no se sube. Recuerda permitir en **Network Access** la IP del servidor.

**Ver y cargar datos.** **MongoDB Compass** (gratis) se conecta con la misma `MONGO_URI`; permite explorar colecciones y usar **Add data → Import JSON or CSV file**. También puedes usar `mongoimport` o `mongosh`, y en el sitio web de Atlas, **Browse Collections**. Al importar JSON, las fechas deben ir como `{"$date": "..."}` y las referencias (`fundacionId`, `usuarioId`) como texto.

**Límites y recomendaciones del plan gratuito (M0)**

- El cluster M0 tiene un límite de almacenamiento (512 MB) y de conexiones simultáneas; revisa los números vigentes en tu panel de Atlas. Cada proceso de `uvicorn` abre su propio pool: si te quedas sin conexiones, agrega `maxPoolSize=10` a la URI y no uses varios workers.
- Haz respaldos antes de tocar datos reales: `mongodump --uri="<URI>" --out=respaldo` (requiere las MongoDB Database Tools).
- Si la contraseña de la base se filtró alguna vez (chat, captura, commit), cámbiala en **Database Access** y actualiza `MONGO_URI`; borrar el mensaje o el commit no basta.
- Para mover datos desde otra base (por ejemplo la de Clever Cloud): `mongodump` de la base origen, `mongorestore` en Atlas y cambiar `MONGO_URI` y `DB_NAME`; el código no cambia.

### Primer uso con seguridad

```powershell
# 1. Crear un administrador (pide la contraseña por consola)
python -m scripts.crear_usuario --email admin@san.com --nombre Admin --rol ADMIN
# 2. Iniciar sesión y copiar el access_token
curl -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d "{\"email\":\"admin@san.com\",\"password\":\"TU_CLAVE\"}"
# 3. Usarlo
curl -H "Authorization: Bearer TOKEN" http://127.0.0.1:8000/api/dashboard/admin/resumen
```

En Swagger (`/docs`) usa el botón **Authorize**: pega el token (sin la palabra `Bearer`).

Para desarrollo también puedes generar un token sin pasar por el login: `python -m scripts.generar_token --rol ADMIN`.

### Codespaces / devcontainer

`.devcontainer/devcontainer.json` usa Python 3.12, crea `api-san/.venv`, instala `requirements-dev.txt` y reenvía el puerto **8000**. En Linux el venv usa `.venv/bin/`, en Windows `.venv\Scripts\`.

| Puerto | Para qué |
|---|---|
| `8000` | La API (`uvicorn`) |
| `27017` | MongoDB local (con Atlas no se usa) |

## 3. Estructura del proyecto

```
FastAPI/
├─ README.md                      ← este documento
├─ GUIA_MODELO_J48.md             guía sin tecnicismos del modelo
├─ .devcontainer/devcontainer.json
└─ api-san/
   ├─ main.py                     crea la app, registra los routers y el manejo de error 503
   ├─ requirements.txt / requirements-dev.txt
   ├─ .env / .env.example
   ├─ app/
   │  ├─ config/
   │  │  ├─ database.py           conexión a Mongo y una variable por colección
   │  │  ├─ seguridad.py          configuración JWT leída del entorno
   │  │  └─ comprobantes.py       carpeta, tamaño máximo, formas de pago y tipos de archivo aceptados
   │  ├─ security.py              crear/validar tokens y dependencias de rol
   │  ├─ passwords.py             contraseñas: BCrypt (formato de Spring); verifica también scrypt antiguo
   │  ├─ routes/                  admin, fundacion, voluntario, prediccion, auth, proyecto, recarga
   │  ├─ controllers/             lógica y cálculos
   │  ├─ models/                  consultas a Mongo (una por colección) + comun.py
   │  └─ views/                   forma final del JSON
   ├─ modelo_j48/                 árbol J48 en Python puro (algoritmo, datos, artefactos)
   ├─ scripts/                    generar_token.py, crear_usuario.py, crear_cuentas_demo.py, poblar_base.py
   ├─ uploads/comprobantes/       comprobantes subidos (se crea sola; en .gitignore)
   └─ tests/                      pytest + mongomock
```

## 4. Cómo se desarrolló, paso a paso

Este es el recorrido completo, en el orden en que se construyó el proyecto.

### Paso 1 — Punto de partida y organización (8–13 nov)

Se subió el proyecto base de FastAPI, se corrigió el `.gitignore` para no versionar el `.venv/` y se configuró GitHub Codespaces (`devcontainer.json`). Luego se **organizó el código en capas** (`routes`, `controllers`, `models`, `views`, `config`) con archivos vacíos por dashboard y por colección. La decisión clave: separar *qué URL existe*, *qué cálculo se hace*, *qué consulta se lanza* y *cómo se ve el JSON*, para que cada archivo haga una sola cosa y sea fácil de encontrar y probar.

### Paso 2 — Conexión a MongoDB

`app/config/database.py` crea un `MongoClient` con un `serverSelectionTimeoutMS=5000` (si Mongo no responde, falla a los 5 segundos en vez de colgarse) y define una variable por colección: `fundaciones`, `proyectos`, `usuarios`, `voluntarios`, `donaciones`, `horas`. Las credenciales salen del `.env` con `python-dotenv`, así que cambiar de base no toca el código.

En `main.py` se registró un manejador para `ConnectionFailure` que devuelve **503** con un mensaje claro cuando no hay conexión.

### Paso 3 — Utilidades comunes (`models/comun.py`)

Antes de escribir consultas se resolvieron los problemas que traen los datos de Spring Boot:

- **Montos**: Spring guarda `BigDecimal` como texto o como `Decimal128` según la versión. `numero()` acepta cualquiera de los dos (y `None`) y devuelve un `int` o `float` normal.
- **Ids**: `clave()` convierte el id de la URL a `ObjectId` para buscar por `_id`; si no es un ObjectId válido lo deja como texto. Las referencias entre colecciones (`fundacionId`, `usuarioId`…) se comparan como texto.
- **Meses**: `ultimos_meses(n)` y `suma_por_mes()` agrupan sumas por mes (`YYYY-MM`) y **rellenan con 0 los meses sin datos**, para que las gráficas de la app no tengan huecos. Las usan tanto donaciones como horas.

### Paso 4 — Modelos (consultas)

Un archivo por colección, sin cálculos, solo preguntas a Mongo: contar donaciones, agrupar fundaciones por estado, listar proyectos de una fundación, contar usuarios distintos con participación activa, etc. Los controladores nunca tocan `pymongo` directamente.

### Paso 5 — Controladores (cálculos)

Aquí está la lógica de negocio: sumar fondos, calcular el **avance** de un proyecto como porcentaje de tiempo transcurrido entre `fechaInicio` y `fechaFin`, decidir el **estado** de un voluntario (`ACTIVO` > `PAUSADO` > `COMPLETADO` > `SIN_ACTIVIDAD`), reunir las fundaciones donde un usuario donó o participa, y lanzar `404` si la fundación o el usuario no existen.

### Paso 6 — Vistas y rutas

Las **vistas** dan al JSON exactamente los nombres que espera la app (`fondosRecaudados`, `donacionesTotales`…). Las **rutas** solo declaran la URL y validan parámetros con `Query` (por ejemplo `meses` entre 1 y 24, `limit` entre 1 y 50 → si no, `422`). `main.py` únicamente hace `include_router(...)` de cada una.

### Paso 7 — Las horas de voluntariado

El modelo de datos de Spring no guarda horas en ninguna tabla, pero el dashboard de voluntario las necesita. Se definió una colección nueva `horas` con la forma `{usuarioId, proyectoId, horas, fecha}` (`fecha` como fecha de Mongo). Mientras no exista, `horasVoluntariado` devuelve `0` y `horas-por-mes` devuelve los meses en cero, sin error.

### Paso 8 — Modelo de predicción J48

Se agregó la predicción de éxito de proyectos (detalle en la [sección 7](#7-modelo-de-predicción-j48)):

1. Se copiaron los 1000 proyectos de ejemplo de la plantilla de Minería de Datos II a un CSV y se generó el ARFF para Weka.
2. Se programó el algoritmo J48 (C4.5) en **Python puro**, siguiendo la implementación de Weka, para no depender de Java ni de scikit-learn.
3. Se entrenó, se evaluó con validación cruzada de 10 pliegues y se guardó el árbol en `artefactos/modelo.json` (la API no reentrena al arrancar).
4. Se crearon `POST /api/prediccion/exito-proyecto` y `GET /api/prediccion/modelo`, con validación de los datos de entrada.

### Paso 9 — Pruebas automáticas

Se agregó `pytest` con `mongomock` (una Mongo simulada en memoria) para probar los endpoints sin una base real. Para el modelo se comprobó que el J48 reproduce **exactamente** el árbol que Weka genera con su dataset de ejemplo `weather.numeric`.

### Paso 10 — Seguridad con JWT

Hasta aquí cualquiera con la URL podía consultar todo. Se implementó en dos etapas:

1. **Validación de tokens y roles** (`app/security.py`): cada router declara qué rol necesita con `dependencies=[Depends(...)]`, de modo que **los controladores no cambiaron**. Se cubrieron los casos de ataque comunes (firma falsa, token expirado, `alg=none`, sin `exp`).
2. **Registro y login propios** (`/api/auth`): contraseñas con scrypt, registro que siempre crea `VOLUNTARIO`, bloqueo por intentos fallidos y un script para crear administradores.

Detalle en la [sección 8](#8-seguridad-jwt-roles-registro-y-login).

### Paso 11 — Verificación

Se ejecutó la suite completa (**83 pruebas en verde**) y se probó con `uvicorn` encendido: sin token → `401`; token `VOLUNTARIO` en el dashboard admin → `403`; token `ADMIN` → `200`; predicción con un token válido → respuesta correcta.

### Paso 12 — Recargas con comprobante, saldo y donaciones

El voluntario necesitaba ver y hacer recargas y donar a sus proyectos, y la API no tenía endpoints para eso (solo la gestión del administrador). Se agregó el ciclo completo:

1. `GET /api/recargas/mias` y `POST /api/recargas` (`routes/recarga_routes.py`, `controllers/recarga_controller.py`, `views/recarga_view.py`).
2. **Aprobar acredita el saldo** (`admin_gestion_controller.cambiar_estado_recarga`) con la marca `acreditada`, para sumar una sola vez aunque el administrador toque el botón dos veces.
3. `POST /api/proyectos/{id}/donar` (`controllers/donacion_controller.py`): descuenta el saldo, suma a `fondos` de la fundación y registra la donación.
4. `models/comun.py` ganó `mover_dinero()`: saldo y fondos se guardan como **texto** (formato de Spring, no se puede usar `$inc`), así que se actualizan leyendo y reemplazando solo si nadie cambió el valor entre tanto (reintenta si cambió) y con `Decimal` para no tener errores de coma flotante.
5. `GET /api/auth/me` devuelve `saldo`, y el catálogo `GET /api/proyectos` suma datos para la predicción de IA.

Detalle y reglas en [Recargas, saldo y donaciones](#recargas-saldo-y-donaciones--apirecargas-y-donar). Verificado con 109 pruebas y con peticiones reales (recargar → aprobar → donar) contra una base temporal.

### Paso 13 — Registro de fundación y creación de proyectos

1. `POST /api/auth/register-fundacion` (público): la fundación se registra y queda `PENDIENTE`, **sin token**; el login responde `403` hasta que un administrador la apruebe. De paso se corrigió que `POST /api/auth/register` aceptara el correo de una fundación (el login busca primero entre usuarios y la dejaba sin acceso): ahora el correo es único entre usuarios y fundaciones.
2. `POST /api/fundacion/{id}/proyectos` (la fundación dueña o un ADMIN): crea un proyecto `ACTIVO` con nombre, descripción, fechas y `recibirDonaciones`; el nombre no se repite dentro de la misma fundación (`409`). Aparece enseguida en el panel de la fundación y en el catálogo `GET /api/proyectos`.

Código: `auth_controller.registrar_fundacion()`, `fundacion_controller.crear_proyecto()`, `proyecto_model.crear()` y `existe_nombre()`. Verificado con peticiones reales contra una base temporal.
3. `PUT` y `DELETE /api/fundacion/{id}/proyectos/{pid}`: la fundación edita (incluido el estado, `TERMINADO` cierra el proyecto) y elimina sus proyectos. Eliminar borra también las participaciones y deja intactas las donaciones. Un proyecto de otra fundación da `404`. `GET /api/dashboard/fundacion/{id}/proyectos` ahora devuelve `id` y los datos de edición. Verificado con 148 pruebas.

### Paso 14 — Compatibilidad con Spring Boot y datos de prueba

Las dos APIs (esta y el backend Spring Boot) comparten la misma base. Se acordó un **contrato de datos** (detalle en [Compatibilidad con Spring Boot](#compatibilidad-con-spring-boot-misma-base)):

1. **Contraseñas en BCrypt** (`$2a$10$` en `contrasena`), el formato de Spring: una cuenta creada en cualquiera de las dos APIs entra en la otra. Las cuentas antiguas con `passwordHash` (scrypt) se migran solas a BCrypt al iniciar sesión.
2. **Valores de Spring al guardar**: rol `USER` para voluntarios (en el token sigue siendo `VOLUNTARIO`) y estados de voluntario `Pendiente` / `Aprobado` / `Rechazado` (la API los muestra como `PENDIENTE` / `ACTIVO` / `RECHAZADO`).
3. **Campos que usa Spring**: al crear proyectos, participaciones y donaciones se guardan también `nombreFundacion`, `duracion`, datos de contacto y las listas de ids (`proyectoIds`, `donacionIds`, `voluntarioIds`, `voluntariosIds`).
4. En Spring, las entidades declaran los campos que escribe FastAPI (para que `save()` no los borre), `Estados.java` reúne el vocabulario común y la carga masiva `/api/data/**` respeta las relaciones.
5. `scripts/poblar_base.py` llena una base vacía con datos de prueba coherentes para las dos APIs (ver [Poblar la base](#poblar-la-base-con-datos-de-prueba-scriptspoblar_basepy)).

Verificado con 160 pruebas (8 leen documentos con la forma exacta que guarda Spring) y compilando el proyecto Spring.

### Paso 15 — CORS para la app Flutter en el navegador

**Problema:** al ejecutar la app Flutter desde el PC (se abre en Chrome o Edge), todas las peticiones fallaban con «No se pudo conectar con el servidor», aunque la API respondía bien con `curl` y desde el teléfono.

**Causa:** un navegador, antes de llamar a otra dirección, pregunta si tiene permiso con una petición `OPTIONS` (*preflight*). La API no tenía CORS, respondía `405 Method Not Allowed` y el navegador bloqueaba todo. La app de Android no usa CORS; por eso allí funcionaba.

**Arreglo:** `main.py` registra `CORSMiddleware` con la configuración de `app/config/cors.py`:
- Permite `http://localhost` y `http://127.0.0.1` en **cualquier puerto** (`flutter run -d chrome` cambia de puerto en cada ejecución). Se apaga con `CORS_PERMITIR_LOCALHOST=false`.
- Permite además los orígenes de `CORS_ORIGINS` (para cuando la app web se publique).
- **Sin credenciales** (`allow_credentials=False`): el token viaja en la cabecera `Authorization`, no en cookies, así que ninguna otra página puede aprovechar una sesión.
- Métodos `GET, POST, PUT, PATCH, DELETE, OPTIONS`; cabeceras `Authorization, Content-Type, Accept`; el navegador recuerda el permiso 10 minutos.

**Verificación:** `tests/test_cors.py` (9 pruebas: localhost permitido en varios puertos, los errores como el `401` llegan al navegador con su cabecera, otros sitios rechazados con `400`, y sin `Origin` nada cambia) → **169 pruebas**. En Render, tras el despliegue, el *preflight* pasó de `405` a `200` y `https://sitio-malicioso.com` recibe `400`.

## 5. Arquitectura y cómo viaja una petición

```
Petición → seguridad (JWT + rol) → routes → controllers → models → MongoDB
                                                  ↓
                                                views → Respuesta JSON
```

| Carpeta | Qué hace | Ejemplo |
|---|---|---|
| `routes/` | Define la URL y valida parámetros; sin lógica | `GET /api/dashboard/admin/resumen` |
| `controllers/` | Junta los datos y hace los cálculos | suma fondos, calcula el avance |
| `models/` | Consultas a Mongo, un archivo por colección | `donacion_model.contar()` |
| `views/` | Arma el JSON con los nombres que espera la app | `resumen_view(...)` |
| `config/` | Conexión y configuración | `database.py`, `seguridad.py` |

### Ejemplo completo: resumen del dashboard general

**Ruta** (`routes/admin_routes.py`), con la seguridad declarada en el router:

```python
router = APIRouter(prefix="/api/dashboard/admin", tags=["Dashboard General"],
                   dependencies=[Depends(requiere_admin)])

@router.get("/resumen")
def resumen():
    return controller.resumen()
```

**Controlador** (`controllers/admin_controller.py`): pide cada dato a su modelo.

```python
def resumen():
    fondos = sum(f["fondos"] for f in fundacion_model.fondos_por_fundacion())
    return admin_view.resumen_view(
        numero(fondos),
        donacion_model.contar(),
        fundacion_model.contar_por_estado()["APROBADA"],
        voluntario_model.usuarios_activos(),
    )
```

**Modelo** (`models/voluntario_model.py`): la consulta.

```python
def usuarios_activos():
    return len(voluntarios.distinct("usuarioId", {"estado": "ACTIVO"}))
```

**Vista** (`views/admin_view.py`): el JSON final.

```python
def resumen_view(fondos, donaciones, fundaciones_aprobadas, voluntarios_activos):
    return {
        "fondosRecaudados": fondos,
        "donacionesTotales": donaciones,
        "fundacionesAprobadas": fundaciones_aprobadas,
        "voluntariosActivos": voluntarios_activos,
    }
```

### Colecciones de MongoDB

Revisa que estos nombres coincidan con los de tu base. Si Spring las creó en singular (`fundacion`, `proyecto`…), cámbialos solo en `app/config/database.py`. Si no coinciden, la API responde con ceros y listas vacías, **sin error**.

| Colección | Campos que usa la API |
|---|---|
| `fundaciones` | `nombre`, `fondos`, `estado` (`APROBADA`/`PENDIENTE`/`RECHAZADA`) |
| `proyectos` | `nombre`, `estado` (`EN_CURSO`…), `fundacionId`, `fechaInicio`, `fechaFin` |
| `usuarios` | `nombre`, `email`, `contrasena` (BCrypt), `rol` (`ADMIN` o `USER`), `telefono`, `saldo` (texto, como Spring: lo acreditan las recargas aprobadas y lo descuentan las donaciones), `voluntarioIds`, `donacionIds`, `fundacionId` (solo cuentas FUNDACION de esta API) |
| `voluntarios` | `usuarioId`, `proyectoId`, `fundacionId`, `estado` (`ACTIVO`/`PAUSADO`/`COMPLETADO`), `rol`. Un registro por cada proyecto en que participa un usuario |
| `donaciones` | `usuarioId`, `fundacionId`, `proyectoId`, `monto`, `fecha`, `estado`. Las que crea la API van `APROBADA`, con nombres de usuario, fundación y proyecto |
| `recargas` | `usuarioId`, `monto`, `tipoPago`, `descripcion`, `fecha`, `estado`, `comprobantePdf` (nombre del archivo guardado) y `acreditada` (si ya se sumó al saldo; las antiguas no la tienen y no tocan el saldo) |
| `horas` | `usuarioId`, `proyectoId`, `horas`, `fecha` (tipo fecha). **No existe en Spring: hay que crearla** |

Si alguna relación está guardada como `@DBRef` en vez de un id en texto, hay que ajustar el filtro en el modelo de esa colección.

### Compatibilidad con Spring Boot (misma base)

El backend Spring Boot lee y escribe las mismas colecciones. Reglas que respetan las dos APIs:

| Tema | Regla |
|---|---|
| Campos | `repository.save()` de Spring **reemplaza el documento completo**: las entidades de Spring declaran todos los campos que escribe esta API. Si aquí se guarda un campo nuevo, hay que agregarlo también a la entidad de Spring |
| Referencias | `usuarioId`, `proyectoId`, `fundacionId` y las listas de ids, como **texto**. `fundacionId` de voluntarios y donaciones es siempre la del proyecto |
| Dinero | Texto (`"25000"`), igual que el `BigDecimal` de Spring |
| Contraseñas | BCrypt `$2a$10$` en `contrasena` |
| Roles guardados | `usuarios.rol`: `ADMIN` o `USER`; `fundaciones.rol`: `FUNDACION` |
| Estados | Fundación, donación y recarga: `APROBADA` / `PENDIENTE` / `RECHAZADA`. Proyecto: `ACTIVO` / `PAUSADO` / `TERMINADO`. Voluntario: `Pendiente` / `Aprobado` / `Rechazado` / `PAUSADO` / `COMPLETADO` |
| Recargas | `acreditada: true` = el monto ya se sumó al saldo; impide acreditar dos veces (Spring la marca al aprobar) |
| Horas | `horas` es un número (cantidad de horas) y `fecha` una fecha |

La tabla completa de campos por colección y las reglas para no romper datos están en la nota **Compatibilidad Spring y FastAPI** de la bóveda (`boveda-api/`).

## 6. Endpoints y cálculos de los dashboards

Todos exigen `Authorization: Bearer <token>` salvo `GET /` y los de `/api/auth/register` y `/login`.

### Dashboard General — `/api/dashboard/admin` (solo `ADMIN`)

| Endpoint | Cálculo |
|---|---|
| `GET /resumen` | `fondosRecaudados`: suma de `Fundacion.fondos` · `donacionesTotales`: conteo de donaciones · `fundacionesAprobadas`: fundaciones `APROBADA` · `voluntariosActivos`: usuarios distintos con una participación `ACTIVO` |
| `GET /donaciones-por-mes?meses=6` | Suma de `Donacion.monto` por mes de `fecha`; los meses sin donaciones salen con `0` |
| `GET /top-fundaciones?limit=5` | Fundaciones ordenadas por `fondos`, de mayor a menor |
| `GET /estado-fundaciones` | Conteo por estado; siempre devuelve los tres |

### Mi Fundación — `/api/dashboard/fundacion/{id}` (`ADMIN`, o `FUNDACION` de esa fundación)

`{id}` es el id de la fundación.

| Endpoint | Cálculo |
|---|---|
| `GET /resumen` | `fondosRecaudados`: `Fundacion.fondos` · `donacionesRecibidas`: donaciones con ese `fundacionId` · `proyectosActivos`: proyectos `EN_CURSO` · `voluntariosInscritos`: usuarios distintos en `Voluntario` |
| `GET /voluntarios-por-estado` | Conteo de `Voluntario` por estado (`ACTIVO`, `PAUSADO`, `COMPLETADO`) |
| `GET /proyectos` | `id`, nombre, estado y `avance` de cada proyecto, más `descripcion`, `fechaInicio`, `fechaFin` y `recibirDonaciones` (lo necesario para editarlo) |

`avance` no existe en el modelo; se calcula con las fechas: porcentaje de tiempo transcurrido entre `fechaInicio` y `fechaFin` (0 si no ha empezado, 100 si ya terminó).

### Mi Actividad — `/api/dashboard/voluntario/{id}` (`ADMIN`, o el propio usuario)

`{id}` es el id del **usuario** (un usuario tiene un registro `Voluntario` por cada proyecto).

| Endpoint | Cálculo |
|---|---|
| `GET /resumen` | `horasVoluntariado`: suma de horas · `proyectosActivos`: participaciones `ACTIVO` · `donacionesRealizadas`: conteo · `fundacionesApoyadas`: fundaciones distintas donde donó o participa · `estado`: `ACTIVO` si tiene alguna participación activa; si no, `PAUSADO`, `COMPLETADO` o `SIN_ACTIVIDAD` |
| `GET /horas-por-mes?meses=6` | Suma de horas por mes; meses sin registro salen con `0` |
| `GET /proyectos` | `id` del proyecto, nombre del proyecto, de la fundación, rol (por defecto `Voluntario`) y `estado` de la participación (`PENDIENTE`, `ACTIVO`, `PAUSADO`, `COMPLETADO` o `RECHAZADO`) |
| `GET /donaciones-recientes?limit=5` | Últimas donaciones con fecha, monto y nombre de la fundación |

### Catálogo de proyectos — `/api/proyectos` (cualquier usuario autenticado)

| Endpoint | Cálculo |
|---|---|
| `GET /api/proyectos` | **Todos** los proyectos de **todas** las fundaciones, ordenados por `nombre`: `id`, `nombre`, `fundacion` (nombre de la fundación, o `null` si no se encuentra), `estado`, `avance` (mismo cálculo por fechas que en Mi Fundación) y `miEstado` (el estado del usuario del token en ese proyecto: `PENDIENTE`, `ACTIVO`... o `null` si no está asociado), más `descripcion`, `fechaInicio`, `fechaFin`, `recibirDonaciones`, `voluntarios` (participaciones que cuentan), `fondosRecaudados` (donaciones `APROBADA` del proyecto), `estadoFundacion` y `sectorFundacion`. Es lo que usa la pestaña *Proyectos → Todos* de la app móvil y la predicción de IA para rellenar sus datos. |
| `POST /api/proyectos/{id}/donar` | El voluntario **dona** a un proyecto en el que participa. Ver la sección de recargas y donaciones. |
| `POST /api/proyectos/{id}/asociarse` | El voluntario del token **pide unirse** al proyecto: se crea su participación en estado `PENDIENTE` (la fundación la acepta o rechaza desde *Voluntarios*). `201`. `409` si ya está asociado, `400` si el proyecto ya terminó, `403` si no es voluntario, `404` si el proyecto no existe. Una solicitud `RECHAZADO` se puede pedir de nuevo. |
| `DELETE /api/proyectos/{id}/asociarse` | El voluntario **deja el proyecto** (o cancela su solicitud): se borra su participación y, si contaba como voluntario de la fundación, se descuenta de `cantidadVoluntarios`. `404` si no estaba asociado. |

### Gestión de la plataforma — `/api/admin` (solo `ADMIN`)

| Endpoint | Qué hace |
|---|---|
| `GET /usuarios?q=&limit=50&skip=0` | Usuarios y voluntarios, ordenados por nombre. `q` filtra por nombre o correo; `limit` 1-200. Responde `{total, items}` y cada usuario trae `id`, `nombre`, `email`, `telefono`, `rol` y `participaciones` (`proyecto`, `fundacion`, `estado`). Nunca devuelve contraseñas. |
| `DELETE /usuarios/{id}` | Elimina al usuario y sus participaciones como voluntario (y descuenta `cantidadVoluntarios` de las fundaciones donde contaba). `400` si intentas eliminar tu propia cuenta, `404` si no existe. |
| `GET /fundaciones` | Todas las fundaciones (`id`, `nombre`, `correo`, `ubicacion`, `estado`, `fondos`, `cantidadVoluntarios`) y su lista de `proyectos` (`id`, `nombre`, `estado`, `avance`). |
| `DELETE /fundaciones/{id}` | Elimina la fundación, **sus proyectos** y las participaciones de voluntarios en ellos. Las **donaciones se conservan** (historial de dinero). `404` si no existe. |
| `PUT /fundaciones/{id}/estado` | Cambia el estado de la fundación: `{"estado": "APROBADA" o "RECHAZADA" o "PENDIENTE"}`. `422` si es otro valor, `404` si no existe. Solo una fundación `APROBADA` puede iniciar sesión. |
| `GET /recargas` | Recargas de saldo con el usuario que las hizo (`usuario`, `email`), `monto`, `tipoPago`, `descripcion`, `fecha`, `estado` y `comprobante` (si tiene PDF). Pendientes primero, luego las más nuevas. |
| `PUT /recargas/{id}/estado` | Cambia el estado de la recarga: `{"estado": "APROBADA" o "RECHAZADA" o "PENDIENTE"}`. `422` si es otro valor, `404` si no existe. **Al aprobar una recarga con `acreditada: false` suma su monto al saldo del usuario (una sola vez)**; al quitarle la aprobación lo devuelve, salvo que ya lo haya gastado (`409`). Las recargas antiguas (sin la marca) no tocan el saldo. |
| `GET /proyectos` | Todos los proyectos con su información completa: `descripcion`, `estado`, `fundacion`, `fechaInicio`, `fechaFin`, `avance`, `recibirDonaciones` y `voluntarios` (participaciones que cuentan). |

Las eliminaciones son **definitivas**. Lo usan las pantallas *Usuarios y voluntarios*, *Fundaciones* y *Proyectos* del menú del administrador de la app móvil.

### Recargas, saldo y donaciones — `/api/recargas` y donar

| Endpoint | Qué hace |
|---|---|
| `GET /api/recargas/mias` | Las recargas del usuario del token (la más reciente primero): `id`, `monto`, `tipoPago`, `fecha`, `estado`, `descripcion`, `comprobante`. Solo ve las suyas (el id sale del token, no de la URL). |
| `POST /api/recargas` | Solo `VOLUNTARIO`. `multipart/form-data` con `monto` (1 a 10.000.000), `tipoPago` (`NEQUI`, `DAVIPLATA`, `TRANSFERENCIA`, `CONSIGNACION`), `comprobante` (PDF, PNG o JPG de hasta 5 MB) y `descripcion` opcional. Queda `PENDIENTE` y `acreditada: false`. `201`. `413` si el archivo pesa de más; `422` si el archivo está vacío, no es PDF/PNG/JPG (se mira el **contenido**, no el nombre) o el monto o tipo de pago no valen. |
| `POST /api/proyectos/{id}/donar` | Solo `VOLUNTARIO`. Cuerpo `{"monto": 30000}` (pesos enteros). Exige **participar** en el proyecto (`ACTIVO`, `PAUSADO` o `COMPLETADO`) → `403`; que el proyecto no haya terminado y tenga `recibirDonaciones` → `400`; y **saldo suficiente** → `409`. Descuenta el saldo, suma a `fondos` de la fundación y crea la donación `APROBADA`; si un paso falla se deshace lo anterior. `201` con `{id, proyectoId, monto, saldo}`. |

Seguridad de los comprobantes: el nombre guardado lo genera el servidor (`<milisegundos>_<hex>.<ext>`), nunca el del cliente; se lee a lo sumo el tamaño máximo + 1 byte; el tipo se decide por los primeros bytes. La carpeta `uploads/` no se versiona. **Con un disco temporal (Render gratis) los archivos se pierden al redesplegar**, y todavía no hay endpoint para que el administrador descargue un comprobante.

Ciclo del dinero: `POST /api/recargas` (pendiente) → el admin aprueba y el saldo sube → `POST /api/proyectos/{id}/donar` y el saldo baja mientras sube el fondo de la fundación.

### Predicción — `/api/prediccion` (cualquier usuario autenticado; no usa MongoDB)

| Endpoint | Qué hace |
|---|---|
| `POST /exito-proyecto` | Recibe los datos de un proyecto y devuelve `exito`, `probabilidad`, `presupuestoCumplido` y `regla` |
| `GET /modelo` | Algoritmo, tamaño del árbol y métricas |

### Códigos de error

| Código | Cuándo |
|---|---|
| `401` | Sin token, inválido, expirado o login incorrecto |
| `403` | Token válido pero sin permiso |
| `404` | La fundación o el usuario no existen |
| `409` | Correo ya registrado |
| `422` | Parámetro o cuerpo inválido |
| `429` | Demasiados intentos de login fallidos |
| `503` | Sin conexión a Mongo, o falta `JWT_SECRET` |

### Gestión de la fundación (crear, editar y eliminar proyectos, y voluntarios: lista, aceptar y rechazar)

| Método | Ruta | Quién | Qué hace |
|---|---|---|---|
| GET | `/api/dashboard/fundacion/{id}/voluntarios` | ADMIN o la FUNDACION dueña | Lista `{id, usuarioId, nombre, email, telefono, proyecto, estado, fecha}`, pendientes primero |
| POST | `/api/fundacion/{id}/proyectos` | ADMIN o la FUNDACION dueña | **Crea un proyecto** `ACTIVO`: `nombre` (2–100), `descripcion` (10–1000), `fechaInicio` y `fechaFin` (`aaaa-mm-dd`, fin ≥ inicio), `recibirDonaciones` (por defecto `true`). `201`; `409` si ya tiene un proyecto con ese nombre; `422` datos inválidos |
| PUT | `/api/fundacion/{id}/proyectos/{pid}` | ADMIN o la FUNDACION dueña | **Edita un proyecto**: los mismos campos que al crear, más `estado` opcional (`ACTIVO`, `PAUSADO` o `TERMINADO`). `200`; `409` si el nombre es de otro proyecto de la fundación; `404` si no existe o es de otra fundación; `422` datos inválidos |
| DELETE | `/api/fundacion/{id}/proyectos/{pid}` | ADMIN o la FUNDACION dueña | **Elimina el proyecto** y las participaciones de voluntarios en él (ajusta `cantidadVoluntarios`); **las donaciones se conservan**. `{eliminado, participacionesEliminadas}`; `404` si no existe o es de otra fundación |
| PUT | `/api/fundacion/{id}/voluntarios/{vid}/aceptar` | ADMIN o la FUNDACION dueña | Estado `ACTIVO` (idempotente) |
| PUT | `/api/fundacion/{id}/voluntarios/{vid}/rechazar` | ADMIN o la FUNDACION dueña | Estado `RECHAZADO` (idempotente) |

Los estados se aceptan en varios formatos (`Aprobado`, `activo`…) y se **muestran** como `PENDIENTE | ACTIVO | PAUSADO | COMPLETADO | RECHAZADO`; en la base se **guardan** con el vocabulario de Spring (`Pendiente`, `Aprobado`, `Rechazado`, y `PAUSADO`/`COMPLETADO` tal cual). `cantidadVoluntarios` de la fundación sube/baja al entrar o salir de `ACTIVO/PAUSADO/COMPLETADO`.

### Normalizar la base (`scripts/normalizar_registros.py`)

`python -m scripts.normalizar_registros --db registros` muestra el plan; con `--aplicar` escribe (deja un respaldo `registros_respaldo_<fecha>`); `--restaurar <respaldo>` vuelve atrás. Convierte los datos de prueba al formato Spring (camelCase, ObjectId, fechas, estados en mayúsculas), fusiona usuarios duplicados y es idempotente. Los usuarios Spring no se modifican.

### Cuentas de demostración (una por rol)

`python -m scripts.crear_cuentas_demo` (desde `api-san/`) crea `admin@san.com` (ADMIN), `fundacion@san.com` (FUNDACION, con 3 solicitudes de voluntarios pendientes) y `voluntario@san.com` (VOLUNTARIO, con 2 proyectos y horas). Las contraseñas se generan al azar y se muestran **una sola vez** por consola; no están en el repositorio. `--borrar` elimina todo lo creado (marcado con `seedDemo`). Para entrar como fundación en la app usa el botón "Iniciar como Fundación".

### Poblar la base con datos de prueba (`scripts/poblar_base.py`)

Para una base vacía (alternativa a generar JSON con Mockaroo). Crea de una vez fundaciones, usuarios, proyectos, participaciones, horas, recargas y donaciones **ya relacionados**: los fondos de cada fundación suman sus donaciones aprobadas, el saldo de cada usuario es lo recargado menos lo donado y cada usuario solo dona a proyectos donde participa.

```powershell
cd api-san
python -m scripts.poblar_base --simular                      # cuántos documentos crearía, sin escribir
python -m scripts.poblar_base                                # 12 fundaciones y 120 usuarios (por defecto)
python -m scripts.poblar_base --fundaciones 20 --usuarios 300 --semilla 7
python -m scripts.poblar_base --borrar                       # elimina solo lo que creó el script
```

- **Seguro**: solo inserta; nunca modifica ni borra documentos existentes. Todo lleva `datosPrueba: true` (declarado también en las entidades de Spring) y `--borrar` elimina únicamente eso. No deja cargar dos veces.
- Correos con el dominio reservado `example.com`. Una contraseña aleatoria para **todas** las cuentas, mostrada una sola vez junto con un correo de administrador, uno de fundación y uno de voluntario.
- Los sectores de las fundaciones son las categorías del modelo J48 (`Educacion`, `Salud`, `Ambiente`, `Social`, `Cultura`).

> Las carpetas `api-san/scripts/` y `api-san/tests/` están en `.gitignore`: existen solo en local y no se suben al repositorio.

### Del `.env` a variables de entorno en el despliegue

El `.env` es solo para tu computador: `python-dotenv` lo lee al arrancar y lo vuelve variable de entorno **dentro de ese proceso**. Está en `.gitignore`, por eso nunca se sube. En un servidor **no subes el `.env`**: configuras las mismas variables en el panel de la plataforma y la API las lee igual (`os.getenv`), porque `load_dotenv()` no pisa las que ya existen.

| Variable | Qué es | Dónde ponerla al desplegar |
|---|---|---|
| `MONGO_URI` | Cadena de MongoDB Atlas (`mongodb+srv://…`) | Render → *Environment* → *Add Environment Variable* |
| `DB_NAME` | Nombre de la base en Atlas | ídem |
| `JWT_SECRET` | Clave que firma los tokens; **distinta** a la de desarrollo, larga y aleatoria | ídem (genérala con `python -c "import secrets;print(secrets.token_urlsafe(48))"`) |

Pasos en Render: *New → Web Service* (repo de la API) → *Environment* → agrega las tres variables → *Deploy*. En GitHub Actions (APK) el equivalente son los *Secrets* del repositorio (*Settings → Secrets and variables → Actions*). Reglas: nunca pongas valores reales en el README, en commits ni en capturas; si una clave se filtró, **cámbiala** (borrar el commit no basta). Verificación: `GET /api/auth/me` sin token responde `401` y un login válido devuelve `access_token`; si falta `JWT_SECRET` el login responde `503`.

## 7. Modelo de predicción J48

### Qué es y por qué

Un **árbol de decisión** es una cadena de preguntas de tipo sí/no que termina en una respuesta. Es **aprendizaje supervisado**: nadie escribió las preguntas, el programa las descubrió estudiando 1000 proyectos de los que ya se sabía si habían sido exitosos. **J48** es la implementación de C4.5 que trae Weka (la herramienta vista en clase); aquí está programado en Python puro, así que no necesita Java, Weka ni scikit-learn.

```
¿Se recaudó al menos el 90 % del presupuesto?
 ├─ Sí → ¿La fundación está aprobada?
 │        ├─ Sí → ÉXITO
 │        └─ No → ¿Dura 187 días o menos?  Sí → ÉXITO · No → NO ÉXITO
 └─ No → ¿Dura más de 176 días? → NO ÉXITO
          (si dura menos, sigue preguntando por voluntarios, categoría…)
```

### Dataset `proyectos_exito_san`

1000 proyectos (SI: 710, NO: 290), sintéticos y con ~8 % de ruido, en `modelo_j48/datos/` (CSV y ARFF).

| Atributo | Tipo | Valores |
|---|---|---|
| `categoriaProyecto` | nominal | Ambiente, Cultura, Educacion, Salud, Social |
| `duracionDias` | numérico | 30 a 240 |
| `voluntariosAsignados` | numérico | 2 a 40 |
| `fondosAsignados`, `fondosRecaudados` | numérico | COP |
| `estadoFundacion` | nominal | APROBADA, PENDIENTE |
| `presupuestoCumplido` | nominal | SI si `fondosRecaudados` ≥ 90 % de `fondosAsignados` (la API lo calcula; no se envía) |
| `trimestreInicio` | nominal | Q1, Q2, Q3, Q4 |
| **`exito`** (clase) | nominal | SI / NO |

### Archivos (`api-san/modelo_j48/`)

| Archivo | Qué hace |
|---|---|
| `j48.py` | El algoritmo: construcción, poda, predicción y guardado |
| `datos.py` | Esquema, lectura del CSV, exportación a ARFF |
| `evaluacion.py` | Validación cruzada estratificada y métricas |
| `entrenar.py` | Entrena, evalúa y guarda los artefactos |
| `predictor.py` | Carga el modelo guardado y predice (lo que usa la API) |
| `artefactos/modelo.json`, `arbol.txt` | Modelo entrenado + métricas, y el árbol en formato de texto de Weka |

### Cómo funciona el algoritmo

1. **Elegir el corte.** En cada nodo se prueba cada atributo: los nominales abren una rama por valor y los numéricos se parten en `<= umbral` / `> umbral`. Gana el de mayor *razón de ganancia* entre los que tienen una ganancia de información al menos igual al promedio. Los cortes numéricos se penalizan con la corrección MDL.
2. **Parar.** Un nodo queda como hoja si todas sus instancias son de la misma clase, si tiene menos de 4, o si ningún corte deja al menos 2 instancias en dos ramas (`-M 2`).
3. **Podar.** Con el árbol completo se estima de forma pesimista el error de cada subárbol (confianza `-C 0.25`) y se reemplaza por una hoja, o por su rama más grande, cuando eso no lo empeora.

### Entrenar

Desde `api-san/`:

```bash
python -m modelo_j48.entrenar
```

Imprime el árbol y las métricas, y reescribe `artefactos/` y el `.arff`. El resultado es determinista. Si cambias el CSV, vuelve a entrenar y reinicia la API.

### Resultados

Árbol de 55 nodos y 35 hojas, con los parámetros por defecto de Weka (`-C 0.25 -M 2`).

| Evaluación | Exactitud | Kappa |
|---|---|---|
| Validación cruzada estratificada, 10 pliegues | **83,2 %** | 0,57 |
| Sobre los datos de entrenamiento | 88,6 % | — |

| Real \ Predicha (validación cruzada) | NO | SI |
|---|---|---|
| **NO** | 186 | 104 |
| **SI** | 64 | 646 |

Reconoce bien los proyectos exitosos (91 %) y le cuesta más reconocer los que fracasan (64 %). La cifra que vale es la de validación cruzada; la de entrenamiento es optimista. Como el dataset es **inventado**, no se sabe cómo se comportaría con proyectos reales.

### Usarlo

```bash
curl -X POST http://127.0.0.1:8000/api/prediccion/exito-proyecto \
  -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" \
  -d '{"categoriaProyecto":"Educacion","duracionDias":120,"voluntariosAsignados":15,
       "fondosAsignados":12500000,"fondosRecaudados":11875000,
       "estadoFundacion":"APROBADA","trimestreInicio":"Q3"}'
```

```json
{
  "exito": "SI",
  "probabilidad": 0.9143,
  "presupuestoCumplido": "SI",
  "regla": ["presupuestoCumplido = SI", "estadoFundacion = APROBADA"]
}
```

En palabras: *"Sí será exitoso, con 91 % de seguridad, porque cumplió el presupuesto y la fundación está aprobada."* `probabilidad` es la proporción de proyectos de entrenamiento de esa hoja que tienen la clase predicha. Un valor fuera de la lista (otra categoría, `RECHAZADA`, `Q5`…) responde `422`.

### Fidelidad con Weka

`j48.py` sigue el código de Weka, incluidos los detalles que cambian el resultado (corrección MDL, ajuste del umbral a un valor existente en los datos, colapso y elevación de subárboles). Una prueba comprueba que reproduce exactamente el árbol de Weka para `weather.numeric`. El árbol de `proyectos_exito_san` **no** se ha comparado contra una ejecución real de Weka; para hacerlo, abre `datos/proyectos_exito_san.arff` en Weka, elige `trees > J48` y compara con `artefactos/arbol.txt`. No maneja valores faltantes ni pesos, porque el dataset no los tiene.

Hay una versión sin tecnicismos en [GUIA_MODELO_J48.md](GUIA_MODELO_J48.md).

## 8. Seguridad: JWT, roles, registro y login

### Idea general

La API **valida JWT** firmados con un secreto (`JWT_SECRET`). Esos tokens pueden venir de dos lugares y ambos funcionan a la vez si comparten el secreto:

1. **El login propio de la API** (`/api/auth/register` y `/login`).
2. **El backend de Spring Boot**, si ya autentica usuarios.

```
App móvil ──login──▶ API (o Spring Boot) ──JWT──▶ App móvil
App móvil ──GET + "Authorization: Bearer <JWT>"──▶ API SAN (valida firma, expiración y rol)
```

### Reglas de acceso

| Endpoints | Quién puede |
|---|---|
| `GET /`, `POST /api/auth/register`, `POST /api/auth/register-fundacion`, `POST /api/auth/login` | Público |
| `GET /api/auth/me` | Cualquier usuario autenticado |
| `/api/dashboard/admin/*` | Solo `ADMIN` |
| `/api/dashboard/fundacion/{id}/*` | `ADMIN`, o rol `FUNDACION` cuyo claim `fundacionId` == `{id}` |
| `/api/dashboard/voluntario/{id}/*` | `ADMIN`, o el usuario cuyo `sub` == `{id}` |
| `/api/prediccion/*` | Cualquier usuario autenticado |
| `GET /api/proyectos` | Cualquier usuario autenticado |
| `GET /api/recargas/mias` | Cualquier usuario autenticado; solo ve **las suyas** (el id sale del token) |
| `POST /api/recargas` | Solo `VOLUNTARIO` |
| `POST /api/proyectos/{id}/donar` | Solo `VOLUNTARIO` que **participa** en el proyecto (`ACTIVO`, `PAUSADO` o `COMPLETADO`) y con saldo suficiente |
| `/api/admin/*` | Solo `ADMIN` |

La regla por `{id}` evita que un voluntario lea el dashboard de otro cambiando el id en la URL.

### Qué debe traer el token

| Claim | Obligatorio | Uso |
|---|---|---|
| `sub` | Sí | Id del usuario |
| `exp` | Sí | Expiración |
| `rol` (o `roles`) | Sí | Texto o lista: `ADMIN`, `FUNDACION`, `VOLUNTARIO`. Se ignoran mayúsculas y el prefijo `ROLE_` de Spring |
| `fundacionId` | Solo `FUNDACION` | Fundación a la que pertenece |
| `iss` | Opcional | Se valida solo si defines `JWT_ISSUER` |

Si Spring usa otros nombres de claim, se cambian en `.env` (`JWT_CLAIM_ROL`, `JWT_CLAIM_FUNDACION`); los valores de rol, en `app/config/seguridad.py`.

### Registro y login

| Endpoint | Qué hace |
|---|---|
| `POST /api/auth/register` | Crea un usuario con rol `VOLUNTARIO` y devuelve el token (201). Campos: `nombre` (2–100), `email` válido, `password` (8–128). `409` si el correo ya es de un usuario **o de una fundación** |
| `POST /api/auth/register-fundacion` | Solicita el alta de una fundación (201, **sin token**): `nombre` (2–100), `correo`, `password` (8–128), `descripcion` (10–500), `contacto` (3–60), `ubicacion` (2–150). Se guarda `PENDIENTE` con `fondos` en 0 y la contraseña con hash; el login responde `403` hasta que un administrador la apruebe (`PUT /api/admin/fundaciones/{id}/estado`). `409` si el correo ya existe |
| `POST /api/auth/login` | Valida correo y contraseña y devuelve el token |
| `GET /api/auth/me` | Perfil del usuario del token |

```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 3600,
  "usuario": {"id": "6736a1...", "nombre": "Ana Pérez", "email": "ana@correo.com", "rol": "VOLUNTARIO", "fundacionId": null}
}
```

El `sub` del token es el `_id` del usuario, por eso `/api/dashboard/voluntario/{ese id}` funciona con ese mismo token. Los usuarios se guardan en `usuarios` con el formato de Spring: `nombre`, `email` (minúsculas), `contrasena` (BCrypt), `rol` = `USER`, `saldo` = `"0"`, `fechaRegistro`, `voluntarioIds`, `donacionIds` y `creadoEn`.

### Medidas de seguridad

- **Firma y algoritmo**: `jwt.decode(..., algorithms=[JWT_ALGORITHM])` con lista fija; un token `alg=none` o con otro algoritmo se rechaza. `exp` y `sub` son obligatorios.
- **Falla cerrada**: sin `JWT_SECRET` responde `503`; nunca acepta tokens sin verificar.
- **Contraseñas**: **BCrypt** (`$2a$`, costo 10), el mismo formato de `BCryptPasswordEncoder` de Spring, en el campo `contrasena`; así la cuenta sirve en las dos APIs. Las cuentas antiguas de esta API con `passwordHash` (scrypt, `scrypt$N$r$p$sal$hash`) se siguen aceptando y **se migran a BCrypt al iniciar sesión**. Nunca se guardan ni se devuelven en texto plano.
- **Sin escalada de privilegios**: el registro público **ignora** cualquier `rol` o `fundacionId` enviado y siempre crea `VOLUNTARIO`. Una fundación solo puede pedir su alta con `POST /api/auth/register-fundacion`: queda `PENDIENTE`, **no recibe token** y no puede iniciar sesión hasta que un administrador la apruebe. Los `ADMIN` se crean solo desde el servidor (y una cuenta `FUNDACION` ya aprobada también se puede crear así):
  ```powershell
  python -m scripts.crear_usuario --email fund@san.com --nombre "Manos Unidas" --rol FUNDACION --fundacion ID_FUNDACION
  ```
- **Login que no filtra información**: correo inexistente y contraseña incorrecta dan el mismo `401` y mensaje; si el correo no existe se verifica contra un hash falso para que el tiempo de respuesta sea parecido.
- **Fuerza bruta**: tras 5 fallos del mismo correo desde la misma IP responde `429` durante 15 minutos, incluso con la contraseña correcta. El contador está en memoria (se reinicia con el servidor y no se comparte entre workers).
- **Correo único**: se comprueba antes de insertar y hay un índice único parcial en Mongo (solo documentos con `email`, para no chocar con usuarios de Spring que no lo tengan).
- Los usuarios de Spring con contraseña **BCrypt** sí entran (ver el apartado siguiente); los que no guardan una contraseña en un formato que se pueda verificar **no pueden entrar**.

### Cuentas del backend Spring Boot (BCrypt)

El login acepta también las cuentas que creó el backend Spring Boot, que guardan la contraseña cifrada con **BCrypt de Java** (`$2a$10$...`, 60 caracteres) en el campo `contrasena`. La verificación se hace con la biblioteca `bcrypt` (`bcrypt==5.0.0`, ya en `requirements.txt`).

| Dónde se busca el correo | Cómo se comprueba la clave | Rol del token |
|---|---|---|
| Colección `usuarios`, campo `email` | `passwordHash` (scrypt antiguo) si existe —y se migra a BCrypt—; si no, `contrasena` en formato BCrypt | `USER` → `VOLUNTARIO`, `ADMIN` → `ADMIN`; un rol ausente o desconocido es `VOLUNTARIO` (**nunca** administrador) |
| Si no está en `usuarios`: colección `fundaciones`, campo `correo` | `contrasena` en BCrypt | `FUNDACION`, con `fundacionId` = el `_id` de la fundación. **Solo si su `estado` es `APROBADA`** (si no, `403`, y únicamente después de acertar la contraseña) |

Decisiones de seguridad:

- **No se modifican las cuentas de Spring.** Al iniciar sesión con una cuenta BCrypt no se cambia nada: un cambio de contraseña en Spring se respeta aquí. Solo las cuentas antiguas con `passwordHash` (scrypt) se reescriben una vez a BCrypt en `contrasena`, para que también entren por Spring.
- **Texto plano rechazado.** Si `contrasena` no empieza por `$2a$`, `$2b$` o `$2y$` (por ejemplo, los datos generados con claves sin cifrar), la cuenta no puede entrar. Es a propósito.
- **Correo sin distinguir mayúsculas** (`Laura@Demo.San` = `laura@demo.san`) y sin espacios sobrantes.
- **72 bytes:** BCrypt solo usa los primeros 72 bytes de la clave (igual que Java); se recortan antes de verificar porque la biblioteca de Python rechazaría las más largas.
- Mismo `401` y mismo mensaje para "correo inexistente" y "clave incorrecta"; el bloqueo por intentos fallidos aplica igual.
- Los roles de Spring (`USER`) se normalizan para que el token siempre traiga `VOLUNTARIO`, `ADMIN` o `FUNDACION`.
- `GET /api/auth/me` también responde para una fundación (busca primero en `usuarios` y después en `fundaciones`).

Verificado con hashes BCrypt generados en formato `$2a$` y con un documento real de la base `registros` (la biblioteca acepta el formato sin errores).

### Archivos de seguridad

| Archivo | Papel |
|---|---|
| `app/config/seguridad.py` | Lee la configuración JWT del entorno |
| `app/security.py` | `crear_token`, `usuario_actual`, `requiere_admin`, `requiere_fundacion`, `requiere_voluntario` |
| `app/passwords.py` | Hash y verificación de contraseñas |
| `app/routes/auth_routes.py`, `controllers/auth_controller.py`, `views/auth_view.py` | Registro, login y perfil |
| `app/models/usuario_model.py` | `buscar_por_email`, `crear` |
| `scripts/generar_token.py`, `scripts/crear_usuario.py` | Herramientas de desarrollo y administración |

## 9. Pruebas

```bash
cd api-san
pytest
```

**169 pruebas en verde**, sin necesitar una base real (`mongomock` simula Mongo en memoria).

| Archivo | Pruebas | Qué cubre |
|---|---|---|
| `tests/test_api.py` | 5 | Los 11 endpoints de dashboards con datos de ejemplo y el catálogo `/api/proyectos` |
| `tests/test_asociarse.py` | 6 | Asociarse y desasociarse de un proyecto: solicitud pendiente, rechazo y reintento, contador de la fundación, validaciones y permisos |
| `tests/test_admin_gestion.py` | 10 | Gestión del admin: listar y eliminar usuarios y fundaciones, detalle de proyectos, permisos (403) y no poder borrarse a sí mismo |
| `tests/test_modelo_j48.py` | 9 | J48 igual al árbol de Weka en `weather.numeric`, validación cruzada, predictor |
| `tests/test_seguridad.py` | 16 | Sin token, token basura, firma falsa, expirado, `alg=none`, sin `exp`, roles, datos ajenos, prefijo `ROLE_`, secreto ausente |
| `tests/test_recargas_propias.py` | 6 | `GET /api/recargas/mias` y `POST /api/recargas`: solo las del usuario, comprobante PDF/PNG/JPG reconocido por su contenido, archivo falso, tamaño, monto, tipo de pago y permisos |
| `tests/test_donar.py` | 20 | Donar descuenta saldo y suma fondos, solo si participa, proyecto cerrado o sin donaciones, saldo insuficiente, deshacer si falla, aprobar recargas acredita (una vez) y no se puede quitar si ya se gastó, flujo completo, datos del catálogo para la IA y `mover_dinero` ante cambios simultáneos |
| `tests/test_editar_eliminar_proyecto.py` | 14 | Editar y eliminar proyectos: cambia los datos y se ve en el panel y el catálogo, terminar cierra el proyecto, nombre propio o repetido, estados antiguos, eliminar borra participaciones y conserva donaciones, contador de voluntarios, permisos y proyectos de otra fundación (404) |
| `tests/test_crear_proyecto.py` | 14 | Crear proyectos: queda `ACTIVO`, aparece en el panel y en el catálogo, nombre repetido solo dentro de la misma fundación, permisos (fundación ajena, voluntario, sin token, admin), fechas y campos inválidos |
| `tests/test_registro_fundacion.py` | 11 | Registro de fundación: queda pendiente y sin token, no entra hasta que el admin la aprueba, correo repetido entre usuarios y fundaciones, validación de cada campo |
| `tests/test_compatibilidad_spring.py` | 8 | Documentos con la forma exacta de Spring (`_class`, `@DBRef`, `Aprobado`, `USER`, BCrypt, horas numéricas) leídos por los dashboards y el login; lo que escribe esta API queda en formato de Spring; migración de cuentas scrypt |
| `tests/test_poblar_base.py` | 4 | `scripts/poblar_base.py`: relaciones y dinero coherentes, marca `datosPrueba` y `--borrar` sin tocar datos reales, correos únicos, login de admin, fundación y voluntario |
| `tests/test_auth.py` | 23 | Hash, registro, rol no elegible, duplicados, validación, login, mensaje genérico, bloqueo por intentos y **cuentas de Spring Boot** (BCrypt) |

`tests/conftest.py` parchea `MongoClient` con `mongomock`, fija un `JWT_SECRET` de pruebas y entrega un cliente con token `ADMIN` (`client`) y otro sin token (`anonimo`).

Dependencias: `requirements.txt` (fastapi, uvicorn, pymongo, python-dotenv, pydantic, PyJWT…) y `requirements-dev.txt` (agrega pytest, ruff, mongomock).

## 10. Cómo agregar un endpoint nuevo

Ejemplo: `GET /api/dashboard/admin/total-usuarios`.

1. **Modelo** (`models/usuario_model.py`):
   ```python
   def contar():
       return usuarios.count_documents({})
   ```
2. **Controlador** (`controllers/admin_controller.py`):
   ```python
   def total_usuarios():
       return {"total": usuario_model.contar()}
   ```
3. **Ruta** (`routes/admin_routes.py`):
   ```python
   @router.get("/total-usuarios")
   def total_usuarios():
       return controller.total_usuarios()
   ```

Aparece automáticamente en `/docs` y hereda la seguridad del router (`ADMIN`). Agrega una prueba en `tests/test_api.py`.

## 11. Solución de problemas

| Síntoma | Causa y solución |
|---|---|
| `ModuleNotFoundError: No module named 'pymongo'` (traceback largo con `SpawnProcess-1`) | Las dependencias no están instaladas en el `.venv`. El error real es la **última línea**; lo demás es la cadena interna de uvicorn. Activa el venv y corre `pip install -r requirements-dev.txt` |
| `No matching distribution found for requeriments-dev.txt` | Faltó `-r` o el nombre está mal escrito. Es `pip install -r requirements-dev.txt` |
| Todo responde `503` | Falta `JWT_SECRET` en `.env`, o no hay conexión a Mongo (revisa `MONGO_URI`) |
| `ServerSelectionTimeoutError` o `Authentication failed` al conectar con Atlas | Tu IP no está en **Network Access**, usuario o contraseña mal copiados, o caracteres especiales sin codificar en la contraseña. Sigue «Conectar con MongoDB Atlas», paso 5 |
| `reports wire version 7, but this version of PyMongo requires at least 9` | La base a la que apunta `MONGO_URI` es un MongoDB 4.0 (por ejemplo el add-on de Clever Cloud) y `pymongo` es demasiado nuevo. Usa Atlas, o fija `pymongo==4.12.1` solo si debes seguir en un servidor 4.0 |
| `Too many connections` o conexiones rechazadas en Atlas | Se agotó el límite de conexiones del plan: agrega `maxPoolSize=10` a la URI y usa un solo worker |
| Todo responde `401` | Falta la cabecera `Authorization: Bearer <token>`, o el token expiró o se firmó con otro secreto |
| Los dashboards devuelven ceros y listas vacías | Los nombres de colección o `DB_NAME` no coinciden con tu base (ver sección 5) |
| `429` en el login | Superaste los intentos fallidos; espera la ventana o reinicia el servidor en desarrollo |

## 12. Pendientes y limitaciones

- **Alinear con Spring Boot**: confirmar secreto, algoritmo y nombres de claims/roles que emite. Si usa RS256, hay que poner la clave pública en `JWT_SECRET` y `JWT_ALGORITHM=RS256`. Las cuentas de Spring con BCrypt ya pueden entrar por este login; los usuarios con contraseña en texto plano (datos generados) no.
- **Producción**: usar **HTTPS**, restringir **CORS** (hoy no hay configurado) y mover el contador de intentos de login a Redis si hay varios workers.
- **Sin** recuperación de contraseña, verificación de correo, refresh tokens ni revocación de tokens (se acorta `JWT_EXPIRA_MINUTOS` o se rota `JWT_SECRET`).
- La colección `horas` se llena con `scripts/poblar_base.py` o con la carga masiva de Spring (`/api/data/hours/add`); mientras esté vacía, las horas valen 0.
- **En Spring**: `/api/data/**` deja cargar datos a cualquier usuario autenticado (debería exigir `ADMIN` en `SecurityConfig`), y `AdminController`/`RecargaController` no comprueban si una recarga ya estaba aprobada antes de sumar el saldo.
- El modelo J48 se entrenó con datos sintéticos y no se ha comparado contra una ejecución real de Weka.
- `requirements.txt` es un `pip freeze` amplio con paquetes que el proyecto no usa directamente (opentelemetry, sentry-sdk…).
