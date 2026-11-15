from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.controllers import admin_gestion_controller as controller
from app.security import Usuario, requiere_admin

# Gestión de la plataforma: solo ADMIN. Las eliminaciones son definitivas.
router = APIRouter(prefix="/api/admin", tags=["Gestión (admin)"], dependencies=[Depends(requiere_admin)])


@router.get("/usuarios")
def usuarios(q: str = "", limit: int = Query(50, ge=1, le=200), skip: int = Query(0, ge=0)):
    """Usuarios y voluntarios (paginado; `q` filtra por nombre o correo)."""
    return controller.usuarios(q, limit, skip)


@router.delete("/usuarios/{id}")
def eliminar_usuario(id: str, admin: Usuario = Depends(requiere_admin)):
    """Elimina al usuario y sus participaciones como voluntario."""
    return controller.eliminar_usuario(id, admin.id)


@router.get("/fundaciones")
def fundaciones():
    """Fundaciones registradas, cada una con su lista de proyectos."""
    return controller.fundaciones()


@router.delete("/fundaciones/{id}")
def eliminar_fundacion(id: str):
    """Elimina la fundación, sus proyectos y las participaciones en ellos."""
    return controller.eliminar_fundacion(id)


@router.get("/proyectos")
def proyectos():
    """Todos los proyectos con su información completa."""
    return controller.proyectos()


class CambioEstado(BaseModel):
    estado: Literal["APROBADA", "RECHAZADA", "PENDIENTE"]


@router.put("/fundaciones/{id}/estado")
def cambiar_estado_fundacion(id: str, cambio: CambioEstado):
    """Cambia el estado de la fundación (solo una APROBADA puede iniciar sesión)."""
    return controller.cambiar_estado_fundacion(id, cambio.estado)


@router.get("/recargas")
def recargas():
    """Recargas de saldo con el usuario que las hizo (pendientes primero)."""
    return controller.recargas()


@router.put("/recargas/{id}/estado")
def cambiar_estado_recarga(id: str, cambio: CambioEstado):
    """Aprueba, rechaza o deja pendiente una recarga."""
    return controller.cambiar_estado_recarga(id, cambio.estado)
