# Proyecto de aula: FastAPI

API desarrollada con Python y FastAPI como parte de un proyecto de aula.

## Requisitos

- Python 3.10 o superior
- pip

## Configuración

Abre una terminal en la carpeta del proyecto y crea un entorno virtual:

```bash
python -m venv .venv
```

Actívalo según tu sistema operativo:

**Windows (PowerShell):**

```powershell
.venv\Scripts\Activate.ps1
```

**Linux o macOS:**

```bash
source .venv/bin/activate
```

Instala las dependencias del proyecto, si existe `requirements.txt`:

```bash
pip install -r requirements.txt
```

Si no existe, instala FastAPI y Uvicorn:

```bash
pip install fastapi uvicorn
```

## Ejecución

Inicia el servidor de desarrollo desde la carpeta del proyecto:

```bash
uvicorn main:app --reload
```

El comando supone que la aplicación está en `main.py` y que la instancia de FastAPI se llama `app`. Cambia `main:app` si la estructura del proyecto es diferente. Por defecto, la API estará en <http://127.0.0.1:8000>.

## Documentación de la API

FastAPI genera documentación interactiva automáticamente:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>

## Entorno virtual y dependencias

Activa el entorno virtual antes de trabajar en el proyecto. Para guardar las dependencias instaladas en `requirements.txt`, ejecuta:

```bash
pip freeze > requirements.txt
```

No subas la carpeta `.venv/` al repositorio; es un entorno local.
