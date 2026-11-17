---
tags: [mongo, despliegue, setup]
fecha: 2026-11-16
---
# Conexión a MongoDB Atlas

Decisión (2026-11-16): la base del proyecto está en **MongoDB Atlas**. Antes se probó el add-on de Clever Cloud, pero corre **MongoDB 4.0.3**, que `pymongo` 4.20 y Compass actuales ya no soportan (se habría tenido que fijar `pymongo==4.12.1`). Atlas ofrece un servidor actual (verificado: 8.0.37) y `pymongo==4.20.0` conecta sin problemas.

No hay cambios de código: `app/config/database.py` lee `MONGO_URI` y `DB_NAME` del entorno ([[Configuracion y ejecucion]], [[Base de datos]]). Guía completa en el README, sección «Conectar con MongoDB Atlas».

## Pasos
1. Cluster gratuito M0 en cloud.mongodb.com.
2. **Database Access**: usuario de base de datos con lectura/escritura.
3. **Network Access**: IP permitida (la propia para desarrollo; `0.0.0.0/0` solo si el hosting no tiene IP fija, con contraseña larga).
4. **Connect → Drivers**: copiar `mongodb+srv://...` y reemplazar `<password>`.
5. `api-san/.env`: `MONGO_URI=<cadena>` y `DB_NAME=<base>`. Codificar caracteres especiales de la contraseña (`@`→`%40`, `:`→`%3A`, `/`→`%2F`, `#`→`%23`, `?`→`%3F`).
6. Probar: `python -c "from app.config.database import client, db; client.admin.command('ping'); print(sorted(db.list_collection_names()))"` desde `api-san/`.
7. Al desplegar: `MONGO_URI`, `DB_NAME` y `JWT_SECRET` como variables de entorno de la plataforma; permitir su IP en Network Access.

## Errores típicos
| Síntoma | Causa |
|---|---|
| `ServerSelectionTimeoutError` | IP no permitida en Network Access, o red que no resuelve `mongodb+srv` |
| `Authentication failed` | usuario/contraseña mal o caracteres sin codificar |
| Conecta pero lista vacía | `DB_NAME` incorrecto o base vacía |
| Muchas conexiones | límite del M0: `maxPoolSize=10` en la URI, un solo worker |

## Estado (2026-11-16)
- Conexión verificada con `pymongo` 4.20.0 (109 pruebas en verde).
- Colecciones existentes: `donaciones`, `donaciones_limpias`, `fundaciones`, `proyectos`, `usuarios`, `voluntarios`. **Faltan `recargas` y `horas`** (se crean al insertar el primer documento; mientras tanto las horas valen 0).
- `donaciones_limpias` no la usa la API (posible copia de trabajo).

## Notas
- M0: 512 MB y límite de conexiones; revisar números vigentes en el panel.
- Compass, `mongoimport`, `mongosh` y *Browse Collections* de Atlas sirven para ver y cargar datos. En JSON, fechas como `{"$date": "..."}` y referencias (`fundacionId`, `usuarioId`) como texto.
- Respaldo: `mongodump --uri="<URI>" --out=respaldo`.
- Si la contraseña se filtra, cambiarla en Database Access (borrar el mensaje o commit no basta).
