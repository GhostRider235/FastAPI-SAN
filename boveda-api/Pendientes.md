---
tags: [todo]
---
# Pendientes / riesgos
- Sin autenticación: lo natural es validar el token del backend Spring Boot.
- La colección `horas` no existe en Spring: crearla o `horasVoluntariado` será 0.
- Confirmar nombres de colecciones (plural/singular) y formato de ids (texto vs DBRef).
- Comparar el árbol J48 con una corrida real de Weka (el ARFF está listo).
- Modelo entrenado con datos sintéticos.
- `requirements.txt` es un `pip freeze` amplio con paquetes ajenos (opentelemetry, sentry-sdk, fastapi-cloud-cli…).
- **Comprobantes en disco:** `uploads/comprobantes/` es local. Con un hosting de disco temporal (Render gratis) se pierden al redesplegar: haría falta almacenamiento externo (S3, Cloudinary...).
- Falta un endpoint para que el administrador **descargue/vea el comprobante** de una recarga.
- `ruff` marca `B008` (`Depends` en argumentos) en todas las rutas: es el patrón normal de FastAPI y se ignora a propósito.
- Las recargas anteriores a la marca `acreditada` no tocan el saldo; si se quisiera acreditarlas habría que decidir cuáles ya las acreditó Spring.
- **Spring Boot** (ver [[Compatibilidad Spring y FastAPI]]): restringir `/api/data/**` a ADMIN en `SecurityConfig`; que `AdminController`/`RecargaController` no sumen saldo a una recarga ya aprobada.
