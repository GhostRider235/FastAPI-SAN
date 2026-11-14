# Guía de la API SAN (dashboards)

Cómo está construida la API de `api-san/`: 11 endpoints `GET` que entregan los datos **ya calculados** para los 3 dashboards de la app móvil, más la predicción de éxito de proyectos con un árbol J48. La API solo lee de MongoDB; no crea ni modifica nada.

## 1. Puesta en marcha

```bash
cd api-san
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env                 # aquí van tus credenciales (paso 2)
uvicorn main:app --reload
```

Para probar todo desde el navegador: <http://127.0.0.1:8000/docs>

## 2. Dónde van las credenciales de MongoDB

En **un solo lugar**: el archivo `api-san/.env` (lo creas copiando `.env.example`). No se toca el código.

```env
MONGO_URI=mongodb+srv://USUARIO:PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
DB_NAME=social_action_network
```

- `MONGO_URI`: la cadena de Atlas (Connect > Drivers) con tu usuario y contraseña, o `mongodb://localhost:27017` si Mongo es local.
- `DB_NAME`: el nombre exacto de tu base de datos.
- `.env` está en `.gitignore`: las credenciales no se suben al repositorio.
- Si la contraseña tiene `@ : / #`, codifícalos (`@` → `%40`).

`app/config/database.py` lee esas variables y define una variable por colección:

```python
fundaciones = db["fundaciones"]
proyectos = db["proyectos"]
usuarios = db["usuarios"]
voluntarios = db["voluntarios"]
donaciones = db["donaciones"]
horas = db["horas"]
```

**Revisa que estos nombres coincidan con los de tu base.** Si Spring Boot las creó en singular (`fundacion`, `proyecto`…), cambia el texto entre comillas solo ahí. Si los nombres no coinciden, la API responde con ceros y listas vacías, sin error.

## 3. Cómo viaja una petición

```
Petición → routes → controllers → models → MongoDB
                         ↓
                       views → Respuesta JSON
```

| Carpeta | Qué hace | Ejemplo |
|---|---|---|
| `routes/` | Define la URL; no tiene lógica | `GET /api/dashboard/admin/resumen` |
| `controllers/` | Junta los datos y hace los cálculos | suma fondos, calcula el avance |
| `models/` | Consultas a Mongo, un archivo por colección | `donacion_model.contar()` |
| `views/` | Arma el JSON con los nombres que espera la app | `resumen_view(...)` |
| `config/` | Conexión y colecciones | `database.py` |

Rutas, controladores y vistas están agrupados por dashboard (`admin`, `fundacion`, `voluntario`); los modelos, por colección.

### Ejemplo completo: resumen del dashboard general

**Ruta** (`routes/admin_routes.py`):

```python
router = APIRouter(prefix="/api/dashboard/admin", tags=["Dashboard General"])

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

`main.py` solo registra los tres routers con `app.include_router(...)`.

## 4. Endpoints y cómo se calcula cada dato

### Dashboard General — `/api/dashboard/admin`

| Endpoint | Cálculo |
|---|---|
| `/resumen` | `fondosRecaudados`: suma de `Fundacion.fondos` · `donacionesTotales`: conteo de donaciones · `fundacionesAprobadas`: fundaciones con estado `APROBADA` · `voluntariosActivos`: usuarios distintos con una participación `ACTIVO` |
| `/donaciones-por-mes?meses=6` | Suma de `Donacion.monto` agrupada por mes de `fecha`. Los meses sin donaciones salen con `0` |
| `/top-fundaciones?limit=5` | Fundaciones ordenadas por `fondos`, de mayor a menor |
| `/estado-fundaciones` | Conteo por estado; siempre devuelve los tres (`APROBADA`, `PENDIENTE`, `RECHAZADA`) |

### Mi Fundación — `/api/dashboard/fundacion/{id}`

`{id}` es el id de la fundación.

| Endpoint | Cálculo |
|---|---|
| `/resumen` | `fondosRecaudados`: `Fundacion.fondos` · `donacionesRecibidas`: donaciones con ese `fundacionId` · `proyectosActivos`: proyectos con estado `EN_CURSO` · `voluntariosInscritos`: usuarios distintos en `Voluntario` |
| `/voluntarios-por-estado` | Conteo de `Voluntario` por estado (`ACTIVO`, `PAUSADO`, `COMPLETADO`) |
| `/proyectos` | Nombre, estado y `avance` de cada proyecto |

`avance` no existe en el modelo, así que se calcula con las fechas: porcentaje de tiempo transcurrido entre `fechaInicio` y `fechaFin` (0 si no ha empezado, 100 si ya terminó).

### Mi Actividad — `/api/dashboard/voluntario/{id}`

`{id}` es el id del **usuario** (un usuario tiene un registro `Voluntario` por cada proyecto).

| Endpoint | Cálculo |
|---|---|
| `/resumen` | `horasVoluntariado`: suma de horas · `proyectosActivos`: participaciones `ACTIVO` · `donacionesRealizadas`: conteo · `fundacionesApoyadas`: fundaciones distintas donde donó o participa · `estado`: `ACTIVO` si tiene alguna participación activa; si no, `PAUSADO`, `COMPLETADO` o `SIN_ACTIVIDAD` |
| `/horas-por-mes?meses=6` | Suma de horas por mes; meses sin registro salen con `0` |
| `/proyectos` | Nombre del proyecto, nombre de la fundación y rol |
| `/donaciones-recientes?limit=5` | Últimas donaciones con fecha, monto y nombre de la fundación |

Errores: `404` si la fundación o el usuario no existen · `422` parámetro inválido · `503` sin conexión a Mongo.

### Predicción J48 — `/api/prediccion`

No usa MongoDB: responde con el árbol de decisión entrenado que vive en `api-san/modelo_j48/` (ver su `README.md`).

| Endpoint | Qué hace |
|---|---|
| `POST /exito-proyecto` | Recibe los datos de un proyecto y devuelve si será exitoso (`exito`: `SI`/`NO`), la `probabilidad` y la `regla` del árbol que se aplicó |
| `GET /modelo` | Algoritmo, tamaño del árbol y métricas del modelo |

## 5. Las horas de voluntariado

El modelo de datos no guarda horas en ninguna tabla. Para que los dos endpoints de horas tengan de dónde leer, la API espera una colección `horas` con este formato:

```json
{ "usuarioId": "6736a1...", "proyectoId": "6736b2...", "horas": 4, "fecha": "2026-11-10T00:00:00Z" }
```

`fecha` debe ser tipo fecha de Mongo. Mientras la colección no exista, `horasVoluntariado` devuelve `0` y `horas-por-mes` devuelve los meses en cero.

## 6. Detalles de compatibilidad con los datos de Spring Boot

Todo está en `models/comun.py`:

- **Montos**: Spring guarda `BigDecimal` como texto o `Decimal128` según la versión. `numero()` acepta cualquiera de los dos y devuelve un número normal.
- **Ids**: `clave()` convierte el id de la URL a `ObjectId` para buscar por `_id`. Las referencias (`fundacionId`, `usuarioId`…) se comparan como texto, como en tu diagrama.
- **Meses**: `suma_por_mes()` es la función que usan tanto donaciones como horas.

Si alguna relación está guardada como `@DBRef` en vez de un id en texto, hay que ajustar el filtro en el modelo de esa colección.

## 7. Probar con curl

```bash
URL=http://127.0.0.1:8000/api/dashboard

curl $URL/admin/resumen
curl "$URL/admin/top-fundaciones?limit=3"
curl $URL/fundacion/ID_FUNDACION/proyectos
curl $URL/voluntario/ID_USUARIO/donaciones-recientes
```

```json
{ "fondosRecaudados": 48200000, "donacionesTotales": 312, "fundacionesAprobadas": 18, "voluntariosActivos": 97 }
```

## 8. Cómo agregar un endpoint nuevo

Ejemplo: `GET /api/dashboard/admin/total-usuarios`.

1. **Modelo** — en `models/usuario_model.py`:

```python
def contar():
    return usuarios.count_documents({})
```

2. **Controlador** — en `controllers/admin_controller.py`:

```python
def total_usuarios():
    return {"total": usuario_model.contar()}
```

3. **Ruta** — en `routes/admin_routes.py`:

```python
@router.get("/total-usuarios")
def total_usuarios():
    return controller.total_usuarios()
```

Aparece automáticamente en `/docs`.

## 9. Dependencias y pruebas

| Librería | Para qué |
|---|---|
| `fastapi` + `uvicorn` | Framework y servidor |
| `pymongo` | Driver de MongoDB |
| `python-dotenv` | Lee el `.env` |
| `pytest` + `mongomock` (dev) | Pruebas con un Mongo simulado en memoria |

```bash
cd api-san && pytest
```

Las pruebas (`tests/test_api.py`) cargan datos de ejemplo y comprueban los 11 endpoints sin necesitar una base real.

## 10. Puertos

| Puerto | Para qué |
|---|---|
| `8000` | La API (`uvicorn`). Es el que usa la app móvil y el que reenvía el Codespace |
| `27017` | El de MongoDB cuando es local. Con Atlas no se usa |

## 11. Pendiente

- **Sin autenticación**: cualquiera con la URL puede consultar los dashboards. Lo natural es validar el mismo token que emite el backend de Spring Boot.
