from fastapi import APIRouter, Depends

from app.controllers import fundacion_controller as controller
from app.security import requiere_fundacion

# Acciones de la fundación sobre sus voluntarios. Solo la propia fundación
# (o un ADMIN) puede usarlas: `requiere_fundacion` compara el `{id}` de la URL.
router = APIRouter(prefix="/api/fundacion", tags=["Gestión de la fundación"], dependencies=[Depends(requiere_fundacion)])


@router.put("/{id}/voluntarios/{voluntario_id}/aceptar")
def aceptar(id: str, voluntario_id: str):
    return controller.cambiar_estado_voluntario(id, voluntario_id, "ACTIVO")


@router.put("/{id}/voluntarios/{voluntario_id}/rechazar")
def rechazar(id: str, voluntario_id: str):
    return controller.cambiar_estado_voluntario(id, voluntario_id, "RECHAZADO")
