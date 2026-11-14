from fastapi import APIRouter, Depends, Query

from app.controllers import admin_controller as controller
from app.security import requiere_admin

router = APIRouter(prefix="/api/dashboard/admin", tags=["Dashboard General"], dependencies=[Depends(requiere_admin)])


@router.get("/resumen")
def resumen():
    return controller.resumen()


@router.get("/donaciones-por-mes")
def donaciones_por_mes(meses: int = Query(6, ge=1, le=24)):
    return controller.donaciones_por_mes(meses)


@router.get("/top-fundaciones")
def top_fundaciones(limit: int = Query(5, ge=1, le=50)):
    return controller.top_fundaciones(limit)


@router.get("/estado-fundaciones")
def estado_fundaciones():
    return controller.estado_fundaciones()
