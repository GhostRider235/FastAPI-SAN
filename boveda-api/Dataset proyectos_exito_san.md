---
tags: [ml, datos]
---
# Dataset `proyectos_exito_san`
1000 proyectos (plantilla de Excel de Minería de Datos II), CSV + ARFF en `modelo_j48/datos/`. Clase `exito`: SI 710, NO 290. Sintético, ~8 % de ruido.

| Atributo | Tipo | Valores |
|---|---|---|
| categoriaProyecto | nominal | Ambiente, Cultura, Educacion, Salud, Social |
| duracionDias | numérico | 30–240 |
| voluntariosAsignados | numérico | 2–40 |
| fondosAsignados / fondosRecaudados | numérico | COP |
| estadoFundacion | nominal | APROBADA, PENDIENTE |
| presupuestoCumplido | nominal | SI/NO (≥ 90 %) |
| trimestreInicio | nominal | Q1–Q4 |
| exito | clase | SI/NO |

Valores nominales en orden alfabético para coincidir con RWeka. Usado por [[Modelo J48]].
