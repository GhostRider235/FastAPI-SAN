from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.controllers import fundacion_controller as controller
from app.security import requiere_fundacion

# Acciones de la fundación sobre sus voluntarios. Solo la propia fundación
# (o un ADMIN) puede usarlas: `requiere_fundacion` compara el `{id}` de la URL.
router = APIRouter(prefix="/api/fundacion", tags=["Gestión de la fundación"], dependencies=[Depends(requiere_fundacion)])


class NuevoProyecto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    nombre: str = Field(min_length=2, max_length=100, examples=["Biblioteca comunitaria"])
    descripcion: str = Field(min_length=10, max_length=1000, examples=["Libros y refuerzo escolar para niños del barrio."])
    fecha_inicio: date = Field(alias="fechaInicio", examples=["2026-12-01"])
    fecha_fin: date = Field(alias="fechaFin", examples=["2027-03-01"])
    recibir_donaciones: bool = Field(True, alias="recibirDonaciones")

    @model_validator(mode="after")
    def _fechas_en_orden(self):
        if self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha de fin no puede ser anterior a la de inicio")
        return self


class EditarProyecto(NuevoProyecto):
    """Como al crear, más el estado (opcional): `TERMINADO` cierra el proyecto a nuevos voluntarios y donaciones."""

    estado: Literal["ACTIVO", "PAUSADO", "TERMINADO"] | None = None


@router.put("/{id}/proyectos/{proyecto_id}")
def editar_proyecto(id: str, proyecto_id: str, datos: EditarProyecto):
    """Edita un proyecto de la fundación `{id}` (solo ella o un ADMIN)."""
    return controller.editar_proyecto(id, proyecto_id, datos.model_dump())


@router.delete("/{id}/proyectos/{proyecto_id}")
def eliminar_proyecto(id: str, proyecto_id: str):
    """Elimina el proyecto y las participaciones de voluntarios en él; las donaciones se conservan."""
    return controller.eliminar_proyecto(id, proyecto_id)


@router.post("/{id}/proyectos", status_code=201)
def crear_proyecto(id: str, datos: NuevoProyecto):
    """Crea un proyecto ACTIVO de la fundación `{id}` (solo ella o un ADMIN)."""
    return controller.crear_proyecto(id, datos.model_dump())


@router.put("/{id}/voluntarios/{voluntario_id}/aceptar")
def aceptar(id: str, voluntario_id: str):
    return controller.cambiar_estado_voluntario(id, voluntario_id, "ACTIVO")


@router.put("/{id}/voluntarios/{voluntario_id}/rechazar")
def rechazar(id: str, voluntario_id: str):
    return controller.cambiar_estado_voluntario(id, voluntario_id, "RECHAZADO")
