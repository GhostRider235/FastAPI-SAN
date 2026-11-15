from fastapi import APIRouter, Depends

from app.controllers import proyecto_controller as controller
from app.security import usuario_actual

# Catálogo público de la plataforma: cualquier usuario autenticado (incluido el
# voluntario) puede explorar los proyectos de todas las fundaciones.
router = APIRouter(prefix="/api/proyectos", tags=["Proyectos"], dependencies=[Depends(usuario_actual)])


@router.get("")
def listar():
    """Todos los proyectos de todas las fundaciones (nombre, fundación, estado, avance)."""
    return controller.listar()
