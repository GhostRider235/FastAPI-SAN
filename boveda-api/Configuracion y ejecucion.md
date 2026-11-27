---
tags: [setup]
---
# Configuración y ejecución
```powershell
cd api-san
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env     # MONGO_URI y DB_NAME
uvicorn main:app --reload  # http://127.0.0.1:8000/docs
```
- `.env`: `MONGO_URI` (local `mongodb://localhost:27017` o Atlas `mongodb+srv://...` (la que usa el proyecto); codificar `@` como `%40`) y `DB_NAME` (el nombre de la base). Está en `.gitignore`. Paso a paso: [[Conexion Atlas]].
- Comprobantes de recarga: `COMPROBANTES_DIR` (por defecto `api-san/uploads/comprobantes`), `COMPROBANTE_MAX_BYTES` (5 MB) y `RECARGA_MONTO_MAX` (10.000.000). La carpeta `uploads/` está en `.gitignore`.
- Cuentas de prueba: `python -m scripts.crear_cuentas_demo` (admin, fundación y `voluntario@san.com` con 3 recargas y saldo de $50.000); `--borrar` las elimina.
- Datos de prueba para una base vacía: `python -m scripts.poblar_base` (`--simular` antes, `--borrar` después); ver [[Compatibilidad Spring y FastAPI]].
- Después de actualizar el código **hay que reiniciar `uvicorn`** si no se lanzó con `--reload`.
- Puertos: 8000 API, 27017 Mongo local.
- Devcontainer (Codespace): Python 3.12, crea `.venv` e instala `requirements-dev.txt`, reenvía 8000, extensiones python/ruff/claude-code. En Linux el venv usa `.venv/bin/`, en Windows `.venv\Scripts\`.
- Dependencias clave: fastapi, uvicorn, **pymongo**, python-dotenv, pydantic. Dev: pytest, ruff, mongomock.
- `.venv/` no se sube al repo.
- Si faltan paquetes en el venv local: [[Error ModuleNotFoundError pymongo]].
