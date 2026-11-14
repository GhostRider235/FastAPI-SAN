# Modelo de predicción J48

Árbol de decisión **J48** (la implementación de C4.5 de Weka) que predice si un proyecto de una fundación será exitoso (`exito = SI / NO`). Es aprendizaje supervisado: se entrena con 1000 proyectos ya etiquetados del dataset `proyectos_exito_san`.

Está escrito en Python puro, sin dependencias: no necesita Java, Weka ni scikit-learn, así que la API lo carga con lo que ya tiene instalado.

## Contenido

| Archivo | Qué hace |
|---|---|
| `j48.py` | El algoritmo: construcción del árbol, poda, predicción y guardado |
| `datos.py` | Esquema del dataset, lectura del CSV y exportación a ARFF |
| `evaluacion.py` | Validación cruzada estratificada y métricas |
| `entrenar.py` | Entrena, evalúa y guarda los artefactos |
| `predictor.py` | Carga el modelo guardado y predice (lo que usa la API) |
| `datos/proyectos_exito_san.csv` | Dataset (tomado de la plantilla de Minería de Datos II) |
| `datos/proyectos_exito_san.arff` | El mismo dataset, listo para abrir en Weka |
| `artefactos/modelo.json` | Modelo entrenado + métricas |
| `artefactos/arbol.txt` | El árbol en el formato de texto de Weka |

## Dataset

| Atributo | Tipo | Valores |
|---|---|---|
| `categoriaProyecto` | nominal | Ambiente, Cultura, Educacion, Salud, Social |
| `duracionDias` | numérico | 30 a 240 |
| `voluntariosAsignados` | numérico | 2 a 40 |
| `fondosAsignados` | numérico | COP |
| `fondosRecaudados` | numérico | COP |
| `estadoFundacion` | nominal | APROBADA, PENDIENTE |
| `presupuestoCumplido` | nominal | SI si `fondosRecaudados` ≥ 90 % de `fondosAsignados` |
| `trimestreInicio` | nominal | Q1, Q2, Q3, Q4 |
| **`exito`** (clase) | nominal | SI (710), NO (290) |

## Entrenar

Desde `api-san/`:

```bash
python -m modelo_j48.entrenar
```

Imprime el árbol y las métricas, y reescribe `artefactos/` y el `.arff`. El resultado es determinista: con el mismo CSV sale siempre el mismo modelo. Si cambias el CSV, vuelve a entrenar y reinicia la API.

## Resultados

Con los parámetros por defecto de Weka (`-C 0.25 -M 2`): árbol de 55 nodos y 35 hojas.

| Evaluación | Exactitud | Kappa |
|---|---|---|
| Validación cruzada estratificada, 10 pliegues | 83,2 % | 0,57 |
| Sobre los datos de entrenamiento | 88,6 % | — |

Matriz de confusión de la validación cruzada:

| Real \ Predicha | NO | SI |
|---|---|---|
| **NO** | 186 | 104 |
| **SI** | 64 | 646 |

El modelo acierta más con los proyectos exitosos (sensibilidad 91 %) que con los que fracasan (64 %). La cifra que vale es la de validación cruzada; la de entrenamiento es optimista. El dataset es sintético e incluye un 8 % de ruido, así que estas cifras no dicen cómo se comportaría con proyectos reales.

## Usarlo

Desde Python:

```python
from modelo_j48 import predictor

predictor.predecir({
    "categoriaProyecto": "Educacion", "duracionDias": 120, "voluntariosAsignados": 15,
    "fondosAsignados": 12500000, "fondosRecaudados": 11875000,
    "estadoFundacion": "APROBADA", "trimestreInicio": "Q3",
})
# {'clase': 'SI', 'probabilidad': 0.914..., 'probabilidades': {'NO': 0.085..., 'SI': 0.914...},
#  'presupuestoCumplido': 'SI', 'regla': ['presupuestoCumplido = SI', 'estadoFundacion = APROBADA']}
```

Desde la API:

```bash
curl -X POST http://127.0.0.1:8000/api/prediccion/exito-proyecto \
  -H "Content-Type: application/json" \
  -d '{"categoriaProyecto":"Educacion","duracionDias":120,"voluntariosAsignados":15,
       "fondosAsignados":12500000,"fondosRecaudados":11875000,
       "estadoFundacion":"APROBADA","trimestreInicio":"Q3"}'
```

```json
{
  "exito": "SI",
  "probabilidad": 0.9143,
  "presupuestoCumplido": "SI",
  "regla": ["presupuestoCumplido = SI", "estadoFundacion = APROBADA"]
}
```

- `probabilidad`: proporción de proyectos de entrenamiento de esa hoja que tienen la clase predicha.
- `regla`: las condiciones del árbol que llevaron a la respuesta, para mostrarlas en la app.
- `presupuestoCumplido` no se envía: la API lo calcula con los fondos.
- Un valor fuera de la lista (otra categoría, `RECHAZADA`, `Q5`…) responde `422`.

`GET /api/prediccion/modelo` devuelve el algoritmo, el tamaño del árbol y las métricas.

## Cómo funciona el algoritmo

1. **Elegir el corte.** En cada nodo se prueba cada atributo: los nominales abren una rama por valor y los numéricos se parten en `<= umbral` / `> umbral`. Gana el de mayor *razón de ganancia* entre los que tienen una ganancia de información al menos igual al promedio.
2. **Parar.** Un nodo queda como hoja si todas sus instancias son de la misma clase, si tiene menos de 4, o si ningún corte deja al menos 2 instancias en dos ramas (`-M 2`).
3. **Podar.** Con el árbol completo, se estima de forma pesimista el error de cada subárbol (confianza `-C 0.25`) y se reemplaza por una hoja, o por su rama más grande, cuando eso no lo empeora.

## Fidelidad con Weka

`j48.py` sigue el código de Weka, incluidos los detalles que cambian el resultado (corrección MDL en cortes numéricos, ajuste del umbral a un valor existente en los datos, colapso y elevación de subárboles). `tests/test_modelo_j48.py` comprueba que reproduce exactamente el árbol que Weka genera para su dataset de ejemplo `weather.numeric`.

El árbol de `proyectos_exito_san` no se ha comparado contra una ejecución real de Weka. Para hacerlo, abre `datos/proyectos_exito_san.arff` en Weka, elige `trees > J48` y compara la salida con `artefactos/arbol.txt`.

No maneja valores faltantes ni instancias con peso, porque el dataset no los tiene.
