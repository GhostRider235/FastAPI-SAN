"""Validación cruzada estratificada y métricas de clasificación."""

import random


def pliegues_estratificados(etiquetas, k=10, semilla=1):
    """Reparte los índices en k pliegues conservando la proporción de clases."""
    por_clase = {}
    for i, y in enumerate(etiquetas):
        por_clase.setdefault(y, []).append(i)
    azar = random.Random(semilla)
    pliegues = [[] for _ in range(k)]
    siguiente = 0
    for clase in sorted(por_clase):
        indices = por_clase[clase]
        azar.shuffle(indices)
        for i in indices:
            pliegues[siguiente % k].append(i)
            siguiente += 1
    return pliegues


def validacion_cruzada(crear_modelo, atributos, clases, filas, etiquetas, k=10, semilla=1):
    """Entrena k modelos y devuelve la matriz de confusión acumulada
    (matriz[real][predicha]) sobre las instancias que cada uno no vio."""
    posicion = {c: i for i, c in enumerate(clases)}
    matriz = [[0] * len(clases) for _ in clases]
    for prueba in pliegues_estratificados(etiquetas, k, semilla):
        fuera = set(prueba)
        entrenamiento = [i for i in range(len(filas)) if i not in fuera]
        modelo = crear_modelo().entrenar(
            atributos, clases, [filas[i] for i in entrenamiento], [etiquetas[i] for i in entrenamiento]
        )
        for i in prueba:
            matriz[posicion[etiquetas[i]]][posicion[modelo.predecir(filas[i])]] += 1
    return matriz


def metricas(matriz, clases):
    total = sum(map(sum, matriz))
    aciertos = sum(matriz[i][i] for i in range(len(clases)))
    exactitud = aciertos / total
    azar = sum(sum(matriz[i]) * sum(fila[i] for fila in matriz) for i in range(len(clases))) / total**2
    por_clase = {}
    for i, clase in enumerate(clases):
        predichas = sum(fila[i] for fila in matriz)
        reales = sum(matriz[i])
        precision = matriz[i][i] / predichas if predichas else 0.0
        sensibilidad = matriz[i][i] / reales if reales else 0.0
        f1 = 2 * precision * sensibilidad / (precision + sensibilidad) if precision + sensibilidad else 0.0
        por_clase[clase] = {"precision": round(precision, 4), "sensibilidad": round(sensibilidad, 4),
                            "f1": round(f1, 4), "instancias": reales}
    return {
        "instancias": total,
        "exactitud": round(exactitud, 4),
        "kappa": round((exactitud - azar) / (1 - azar), 4) if azar < 1 else 0.0,
        "porClase": por_clase,
        "matrizConfusion": {real: dict(zip(clases, matriz[i])) for i, real in enumerate(clases)},
    }
