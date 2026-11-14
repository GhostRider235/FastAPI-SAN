from fastapi import APIRouter, Depends, Query

from app.controllers import voluntario_controller as controller
from app.security import requiere_voluntario

router = APIRouter(prefix="/api/dashboard/voluntario", tags=["Mi Actividad"], dependencies=[Depends(requiere_voluntario)])


@router.get("/{id}/resumen")
def resumen(id: str):
    return controller.resumen(id)


@router.get("/{id}/horas-por-mes")
def horas_por_mes(id: str, meses: int = Query(6, ge=1, le=24)):
    return controller.horas_por_mes(id, meses)


@router.get("/{id}/proyectos")
def proyectos(id: str):
    return controller.proyectos(id)


@router.get("/{id}/donaciones-recientes")
def donaciones_recientes(id: str, limit: int = Query(5, ge=1, le=50)):
    return controller.donaciones_recientes(id, limit)
