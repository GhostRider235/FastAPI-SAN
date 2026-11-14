from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.controllers import prediccion_controller as controller
from app.security import usuario_actual

router = APIRouter(prefix="/api/prediccion", tags=["Predicción J48"], dependencies=[Depends(usuario_actual)])


class Proyecto(BaseModel):
    categoriaProyecto: Literal["Ambiente", "Cultura", "Educacion", "Salud", "Social"]
    duracionDias: int = Field(ge=1, examples=[120])
    voluntariosAsignados: int = Field(ge=0, examples=[15])
    fondosAsignados: float = Field(gt=0, examples=[12500000])
    fondosRecaudados: float = Field(ge=0, examples=[11875000])
    estadoFundacion: Literal["APROBADA", "PENDIENTE"]
    trimestreInicio: Literal["Q1", "Q2", "Q3", "Q4"]


@router.post("/exito-proyecto")
def exito_proyecto(proyecto: Proyecto):
    return controller.exito_proyecto(proyecto.model_dump())


@router.get("/modelo")
def modelo():
    return controller.modelo()
