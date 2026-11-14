"""Carga el modelo entrenado y predice el éxito de un proyecto."""

import json
from functools import lru_cache
from pathlib import Path

from modelo_j48 import datos
from modelo_j48.j48 import J48

DIR_ARTEFACTOS = Path(__file__).parent / "artefactos"
RUTA_MODELO = DIR_ARTEFACTOS / "modelo.json"


@lru_cache
def _artefacto():
    if not RUTA_MODELO.exists():
        raise FileNotFoundError(f"No existe {RUTA_MODELO}. Ejecuta: python -m modelo_j48.entrenar")
    return json.loads(RUTA_MODELO.read_text(encoding="utf-8"))


@lru_cache
def _modelo():
    return J48.desde_dict(_artefacto()["modelo"])


def predecir(proyecto):
    """`proyecto`: dict con los atributos del dataset. `presupuestoCumplido` es
    opcional: si falta se deriva de los fondos, como en el dataset."""
    registro = dict(proyecto)
    if registro.get("presupuestoCumplido") is None:
        registro["presupuestoCumplido"] = datos.presupuesto_cumplido(
            registro["fondosAsignados"], registro["fondosRecaudados"]
        )
    modelo = _modelo()
    probabilidades, regla = modelo.explicar(datos.a_fila(registro))
    por_clase = dict(zip(modelo.clases, probabilidades))
    clase = max(modelo.clases, key=por_clase.get)
    return {
        "clase": clase,
        "probabilidad": por_clase[clase],
        "probabilidades": por_clase,
        "presupuestoCumplido": registro["presupuestoCumplido"],
        "regla": regla,
    }


def info():
    """Descripción del modelo y sus métricas, sin el árbol serializado."""
    return {k: v for k, v in _artefacto().items() if k != "modelo"}
