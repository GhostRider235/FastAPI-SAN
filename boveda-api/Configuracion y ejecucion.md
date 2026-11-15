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
- `.env`: `MONGO_URI` (local `mongodb://localhost:27017` o Atlas `mongodb+srv://...`; codificar `@` como `%40`) y `DB_NAME=social_action_network`. Está en `.gitignore`.
- Puertos: 8000 API, 27017 Mongo local.
- Devcontainer (Codespace): Python 3.12, crea `.venv` e instala `requirements-dev.txt`, reenvía 8000, extensiones python/ruff/claude-code. En Linux el venv usa `.venv/bin/`, en Windows `.venv\Scripts\`.
- Dependencias clave: fastapi, uvicorn, **pymongo**, python-dotenv, pydantic. Dev: pytest, ruff, mongomock.
- `.venv/` no se sube al repo.
- Si faltan paquetes en el venv local: [[Error ModuleNotFoundError pymongo]].
