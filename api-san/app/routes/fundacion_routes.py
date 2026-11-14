from fastapi import APIRouter

from app.controllers import fundacion_controller as controller

router = APIRouter(prefix="/api/dashboard/fundacion", tags=["Mi Fundación"])


@router.get("/{id}/resumen")
def resumen(id: str):
    return controller.resumen(id)


@router.get("/{id}/voluntarios-por-estado")
def voluntarios_por_estado(id: str):
    return controller.voluntarios_por_estado(id)


@router.get("/{id}/proyectos")
def proyectos(id: str):
    return controller.proyectos(id)
