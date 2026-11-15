from fastapi import APIRouter, Depends

from app.controllers import proyecto_controller as controller
from app.security import Usuario, usuario_actual

# Catálogo de la plataforma: cualquier usuario autenticado (incluido el
# voluntario) puede explorar los proyectos de todas las fundaciones.
router = APIRouter(prefix="/api/proyectos", tags=["Proyectos"])


@router.get("")
def listar(usuario: Usuario = Depends(usuario_actual)):
    """Todos los proyectos (id, nombre, fundación, estado, avance) y `miEstado` del usuario en cada uno."""
    return controller.listar(usuario.id)


@router.post("/{id}/asociarse", status_code=201)
def asociarse(id: str, usuario: Usuario = Depends(usuario_actual)):
    """Solicita unirse al proyecto (queda PENDIENTE hasta que la fundación lo acepte)."""
    return controller.asociarse(usuario, id)


@router.delete("/{id}/asociarse")
def desasociarse(id: str, usuario: Usuario = Depends(usuario_actual)):
    """Deja el proyecto: elimina la participación del usuario."""
    return controller.desasociarse(usuario, id)
