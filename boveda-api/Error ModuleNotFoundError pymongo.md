---
tags: [problema, error]
fecha: 2026-11-14
---
# Error: `ModuleNotFoundError: No module named 'pymongo'`

## Qué se ve
Al correr `uvicorn main:app --reload` aparece `Process SpawnProcess-1` con un traceback larguísimo que termina en `main.py` línea 3: `from pymongo.errors import ConnectionFailure`.

## Cómo leerlo
Casi todo el traceback (`multiprocessing`, `uvicorn/_subprocess.py`, `server.py`, `config.py`, `importer.py`) es la cadena interna de uvicorn al importar `main:app`. El error real es la **última línea**: Python no encuentra `pymongo`. `--reload` lanza la app en un subproceso, de ahí "SpawnProcess-1".

## Por qué
`pymongo==4.20.0` figura en `requirements.txt`, pero **no está instalado en el `.venv` local**: en `.venv/Lib/site-packages` hay fastapi y uvicorn, pero ninguna carpeta pymongo. Faltó correr `pip install -r requirements.txt` en este venv (o falló).

## Solución
```powershell
cd api-san
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn main:app --reload
```
Comprobar: `python -c "import pymongo; print(pymongo.version)"`.
Después, si Mongo no responde, la API arranca pero devuelve 503; revisar `.env` ([[Configuracion y ejecucion]], [[Arquitectura]]).
