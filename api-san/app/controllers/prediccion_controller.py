from app.views import prediccion_view
from modelo_j48 import predictor


def exito_proyecto(proyecto):
    return prediccion_view.prediccion_view(predictor.predecir(proyecto))


def modelo():
    return predictor.info()
