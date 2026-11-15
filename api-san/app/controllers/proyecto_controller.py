from app.controllers.fundacion_controller import _avance
from app.models import fundacion_model, proyecto_model
from app.views import proyecto_view


def listar():
    """Catálogo general: todos los proyectos con el nombre de su fundación."""
    proyectos = proyecto_model.todos()
    fundaciones = fundacion_model.nombres_por_id([p["fundacionId"] for p in proyectos if p.get("fundacionId")])
    return [proyecto_view.catalogo_view(p, fundaciones.get(p.get("fundacionId")), _avance(p)) for p in proyectos]
