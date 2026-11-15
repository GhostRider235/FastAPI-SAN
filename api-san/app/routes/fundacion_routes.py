from fastapi import APIRouter, Depends

from app.controllers import fundacion_controller as controller
from app.security import requiere_fundacion

router = APIRouter(prefix="/api/dashboard/fundacion", tags=["Mi Fundación"], dependencies=[Depends(requiere_fundacion)])


@router.get("/{id}/resumen")
def resumen(id: str):
    return controller.resumen(id)


@router.get("/{id}/voluntarios-por-estado")
def voluntarios_por_estado(id: str):
    return controller.voluntarios_por_estado(id)


@router.get("/{id}/proyectos")
def proyectos(id: str):
    return controller.proyectos(id)


@router.get("/{id}/voluntarios")
def voluntarios(id: str):
    """Lista de voluntarios de la fundación (pendientes primero)."""
    return controller.voluntarios(id)
