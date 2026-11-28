from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import ConnectionFailure

from app.config import cors
from app.routes.admin_gestion_routes import router as admin_gestion_router
from app.routes.admin_routes import router as admin_router
from app.routes.auth_routes import router as auth_router
from app.routes.fundacion_routes import router as fundacion_router
from app.routes.gestion_fundacion_routes import router as gestion_fundacion_router
from app.routes.prediccion_routes import router as prediccion_router
from app.routes.proyecto_routes import router as proyecto_router
from app.routes.recarga_routes import router as recarga_router
from app.routes.voluntario_routes import router as voluntario_router

app = FastAPI(title="API SAN - Social Action Network")

# Permite que la app Flutter ejecutada en un navegador llame a la API
# (ver app/config/cors.py). Sin esto el navegador bloquea todas las peticiones.
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors.CORS_ORIGINS,
    allow_origin_regex=cors.CORS_ORIGIN_REGEX,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    max_age=600,
)

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(admin_gestion_router)
app.include_router(fundacion_router)
app.include_router(gestion_fundacion_router)
app.include_router(voluntario_router)
app.include_router(prediccion_router)
app.include_router(proyecto_router)
app.include_router(recarga_router)


@app.exception_handler(ConnectionFailure)
def error_base_de_datos(request, exc):
    return JSONResponse(status_code=503, content={"detail": "No se pudo conectar a la base de datos"})


@app.get("/", tags=["Estado"])
def estado():
    return {"api": "SAN", "docs": "/docs"}
