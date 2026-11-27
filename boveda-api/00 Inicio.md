---
tags: [indice, san]
---
# Proyecto SAN (Social Action Network)

API en **FastAPI** + **MongoDB** que alimenta 3 dashboards de una app móvil (datos de un backend Spring Boot) y ofrece una predicción de éxito de proyectos con un árbol de decisión **J48**. Proyecto de aula, Ingeniería de Sistemas, semestre 8.

## Mapa
- [[Arquitectura]] — capas routes → controllers → models → views
- [[Endpoints]] — dashboards, predicción, catálogo, gestión del admin, **recargas y donaciones**
- [[Recargas y donaciones]] — el ciclo del dinero (recargar con comprobante, aprobar, donar)
- [[Base de datos]] — colecciones de Mongo
- [[Modelo J48]] — algoritmo, métricas
- [[Dataset proyectos_exito_san]]
- [[Configuracion y ejecucion]] — .env, uvicorn, devcontainer
- [[Conexion Atlas]] — conectar la API a MongoDB Atlas
- [[Compatibilidad Spring y FastAPI]] — contrato de datos para que las dos APIs usen la misma base sin errores
- [[Seguridad JWT]] — autenticación y roles
- [[Pruebas]]
- [[Error ModuleNotFoundError pymongo]] — error de terminal explicado
- [[Pendientes]]

## Estructura de carpetas
```
FastAPI/
├─ README.md (documentación completa), GUIA_MODELO_J48.md
├─ .devcontainer/devcontainer.json   (Codespace, Python 3.12, puerto 8000)
├─ boveda/                           (esta bóveda)
└─ api-san/
   ├─ main.py                        (app FastAPI, registra los routers: auth, admin, admin_gestion, fundacion, gestion_fundacion, voluntario, prediccion, proyecto y recarga)
   ├─ app/{config,routes,controllers,models,views}
   ├─ modelo_j48/                    (J48 en Python puro)
   ├─ tests/                         (pytest + mongomock)
   ├─ requirements.txt / requirements-dev.txt
   └─ .env / .env.example
```
Repositorio git, rama `main`.
