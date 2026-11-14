"""Entrena el J48 y guarda los artefactos que usa la API.

Uso (desde api-san/):  python -m modelo_j48.entrenar
"""

import json

from modelo_j48 import datos
from modelo_j48.evaluacion import metricas, validacion_cruzada
from modelo_j48.j48 import J48
from modelo_j48.predictor import DIR_ARTEFACTOS, RUTA_MODELO

RUTA_ARBOL = DIR_ARTEFACTOS / "arbol.txt"


def entrenar():
    filas, etiquetas = datos.cargar()
    datos.exportar_arff()

    matriz_cv = validacion_cruzada(J48, datos.ATRIBUTOS, datos.CLASES, filas, etiquetas)
    modelo = J48().entrenar(datos.ATRIBUTOS, datos.CLASES, filas, etiquetas)

    posicion = {c: i for i, c in enumerate(datos.CLASES)}
    matriz = [[0] * len(datos.CLASES) for _ in datos.CLASES]
    for fila, real in zip(filas, etiquetas):
        matriz[posicion[real]][posicion[modelo.predecir(fila)]] += 1

    artefacto = {
        "algoritmo": "J48 (C4.5) -C 0.25 -M 2",
        "dataset": datos.RELACION,
        "clase": datos.CLASE,
        "hojas": modelo.hojas(),
        "tamanoArbol": modelo.tamano(),
        "metricas": {
            "validacionCruzada10": metricas(matriz_cv, datos.CLASES),
            "entrenamiento": metricas(matriz, datos.CLASES),
        },
        "modelo": modelo.a_dict(),
    }
    DIR_ARTEFACTOS.mkdir(exist_ok=True)
    RUTA_MODELO.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    RUTA_ARBOL.write_text(modelo.texto() + "\n", encoding="utf-8")
    return modelo, artefacto


if __name__ == "__main__":
    modelo, artefacto = entrenar()
    cv = artefacto["metricas"]["validacionCruzada10"]
    print(modelo.texto())
    print(f"\nExactitud (validación cruzada, 10 pliegues): {cv['exactitud']:.2%}  kappa: {cv['kappa']}")
    print(f"Exactitud (entrenamiento): {artefacto['metricas']['entrenamiento']['exactitud']:.2%}")
    print(f"Matriz de confusión CV (real -> predicha): {cv['matrizConfusion']}")
    print(f"\nModelo guardado en {RUTA_MODELO}")
