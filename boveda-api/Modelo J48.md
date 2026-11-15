---
tags: [ml, j48]
---
# Modelo J48
Árbol de decisión (C4.5 / J48 de Weka), aprendizaje supervisado, **Python puro** en `api-san/modelo_j48/` (sin Java, Weka ni sklearn). Predice si un proyecto será exitoso (`exito` SI/NO). Datos: [[Dataset proyectos_exito_san]].

## Archivos
| Archivo | Función |
|---|---|
| `j48.py` | algoritmo: ganancia/razón de ganancia, corrección MDL en cortes numéricos, poda pesimista (`-C 0.25`), `-M 2`, elevación de subárboles; `explicar()` da probabilidades y regla |
| `datos.py` | esquema, `presupuesto_cumplido` (SI si recaudado ≥ 90 % de asignado), carga CSV, exporta ARFF |
| `evaluacion.py` | validación cruzada estratificada de 10 pliegues, métricas |
| `entrenar.py` | `python -m modelo_j48.entrenar` (desde `api-san/`) regenera `artefactos/modelo.json`, `arbol.txt` y el `.arff` |
| `predictor.py` | carga `modelo.json` (lru_cache), `predecir()`, `info()` |

## Resultados
Árbol de 55 nodos / 35 hojas. CV10: exactitud **83,2 %**, kappa 0,57. Entrenamiento 88,6 %.
Matriz CV (real→predicha): NO: 186/104; SI: 64/646. Sensibilidad SI 91 %, NO 64 %.

## Notas
- `presupuestoCumplido` no se envía; se deriva de los fondos.
- Fidelidad con Weka comprobada en test con `weather.numeric`; no comparado contra Weka real con este dataset.
- Datos sintéticos con 8 % de ruido.
- No maneja valores faltantes ni pesos.
- Ejemplo: Educacion, 120 días, 15 voluntarios, 12.5M asignados, 11.875M recaudados, APROBADA, Q3 → SI, 0.9143, regla `presupuestoCumplido = SI`, `estadoFundacion = APROBADA`.
