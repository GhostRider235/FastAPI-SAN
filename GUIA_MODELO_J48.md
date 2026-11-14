# Guía rápida: el modelo de predicción J48

Explicación breve, sin tecnicismos, de qué se hizo y cómo usarlo.

## 1. ¿Qué se hizo?

Se le agregó a la API una función nueva: **predecir si un proyecto de una fundación va a ser exitoso o no**.

La app móvil envía los datos de un proyecto y la API responde `SI` o `NO`, qué tan segura está y por qué.

## 2. ¿Qué es un modelo J48?

Es un **árbol de decisión**: una cadena de preguntas de tipo "sí o no" que termina en una respuesta. Por ejemplo:

```
¿Se recaudó al menos el 90 % del presupuesto?
 ├─ Sí → ¿La fundación está aprobada?
 │        ├─ Sí → ÉXITO
 │        └─ No → ¿Dura 187 días o menos?  Sí → ÉXITO · No → NO ÉXITO
 └─ No → ¿Dura más de 176 días? → NO ÉXITO
          (si dura menos, sigue preguntando por voluntarios, categoría…)
```

Se llama **supervisado** porque nadie escribió esas preguntas a mano: el programa las descubrió solo, estudiando 1000 proyectos de ejemplo de los que ya se sabía si habían sido exitosos.

## 3. ¿Cómo se hizo? (paso a paso)

1. **Se tomaron los datos.** Los 1000 proyectos de ejemplo estaban en la plantilla de Excel de Minería de Datos II. Se copiaron a un archivo sencillo (`proyectos_exito_san.csv`).
2. **Se escribió el "aprendiz".** Un programa que sigue el mismo método que J48 de Weka (la herramienta vista en clase), pero sin necesidad de instalar Weka ni Java.
3. **Se entrenó.** El programa leyó los 1000 proyectos y armó el árbol: 35 respuestas posibles.
4. **Se evaluó.** Se le escondió una parte de los proyectos, se le pidió adivinarlos y se comparó con la respuesta real. Esto se repitió 10 veces con partes distintas.
5. **Se guardó el árbol.** Así la API no tiene que volver a aprender cada vez que se enciende.
6. **Se conectó a la API.** Se crearon dos direcciones nuevas para que la app móvil pueda consultar el modelo.
7. **Se verificó.** 13 pruebas automáticas, todas correctas, y una prueba real con la API encendida.

## 4. ¿Qué tan bueno es?

**Acierta en 83 de cada 100 proyectos.**

- Reconoce bien los proyectos exitosos: 91 de cada 100.
- Le cuesta más reconocer los que fracasan: 64 de cada 100.

Importante: los 1000 proyectos de ejemplo son **inventados** (datos de práctica). El modelo sirve para el proyecto de aula, pero no se sabe cómo se comportaría con proyectos reales.

## 5. ¿Qué datos necesita?

| Dato | Ejemplo |
|---|---|
| Categoría del proyecto | Educacion, Salud, Ambiente, Social o Cultura |
| Duración en días | 120 |
| Voluntarios asignados | 15 |
| Fondos asignados (presupuesto) | 12 500 000 |
| Fondos recaudados | 11 875 000 |
| Estado de la fundación | APROBADA o PENDIENTE |
| Trimestre de inicio | Q1, Q2, Q3 o Q4 |

## 6. ¿Qué responde?

```json
{
  "exito": "SI",
  "probabilidad": 0.9143,
  "presupuestoCumplido": "SI",
  "regla": ["presupuestoCumplido = SI", "estadoFundacion = APROBADA"]
}
```

En palabras: *"Sí será exitoso, con 91 % de seguridad, porque cumplió el presupuesto y la fundación está aprobada."*

## 7. ¿Cómo se prueba?

1. Encender la API (desde la carpeta `api-san`):
   ```bash
   uvicorn main:app --reload
   ```
2. Abrir en el navegador: <http://127.0.0.1:8000/docs>
3. Buscar la sección **Predicción J48**, abrir `POST /api/prediccion/exito-proyecto`, pulsar **Try it out**, llenar los datos y pulsar **Execute**.

La otra dirección, `GET /api/prediccion/modelo`, muestra qué tan bueno es el modelo.

## 8. ¿Dónde está cada cosa?

Todo vive en la carpeta `api-san/modelo_j48/`:

| Archivo | Para qué sirve |
|---|---|
| `datos/proyectos_exito_san.csv` | Los 1000 proyectos de ejemplo |
| `datos/proyectos_exito_san.arff` | Los mismos datos, listos para abrir en Weka |
| `j48.py` | El programa que aprende y arma el árbol |
| `entrenar.py` | Lo que se ejecuta para entrenar |
| `artefactos/modelo.json` | El árbol ya aprendido, el que usa la API |
| `artefactos/arbol.txt` | El árbol completo, para leerlo |
| `README.md` | La explicación técnica |

## 9. ¿Y si cambian los datos?

Si se agregan o corrigen proyectos en el archivo `.csv`, hay que volver a entrenar (desde `api-san`) y reiniciar la API:

```bash
python -m modelo_j48.entrenar
```

## 10. Otros cambios que se hicieron

- Se instaló un paquete de 67 "skills" (ayudas especializadas) para Claude Code. Se activan al reiniciarlo.
- La carpeta `extra-info/` ya no se sube al repositorio. Los archivos siguen en el computador.
- Todo quedó guardado en la rama `modelo-j48`, separada de la principal (`main`).

## 11. Lo que quedó pendiente

No se comparó el árbol contra el programa Weka real. Sí se comprobó que el programa da el mismo resultado que Weka con un ejemplo clásico de clase (`weather`). Para hacer la comparación completa: abrir el archivo `.arff` en Weka, elegir `trees > J48` y comparar con `arbol.txt`.
