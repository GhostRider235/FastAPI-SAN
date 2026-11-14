"""Esquema y carga del dataset `proyectos_exito_san` (ver README.md)."""

import csv
from pathlib import Path

DIRECTORIO = Path(__file__).parent
RUTA_CSV = DIRECTORIO / "datos" / "proyectos_exito_san.csv"
RUTA_ARFF = DIRECTORIO / "datos" / "proyectos_exito_san.arff"
RELACION = "proyectos_exito_san"

CLASE = "exito"
CLASES = ["NO", "SI"]

# Los valores nominales van en orden alfabético, igual que los niveles de un
# factor de R, para que el árbol coincida con el que entrena RWeka desde el CSV.
ATRIBUTOS = [
    {"nombre": "categoriaProyecto", "tipo": "nominal",
     "valores": ["Ambiente", "Cultura", "Educacion", "Salud", "Social"]},
    {"nombre": "duracionDias", "tipo": "numerico"},
    {"nombre": "voluntariosAsignados", "tipo": "numerico"},
    {"nombre": "fondosAsignados", "tipo": "numerico"},
    {"nombre": "fondosRecaudados", "tipo": "numerico"},
    {"nombre": "estadoFundacion", "tipo": "nominal", "valores": ["APROBADA", "PENDIENTE"]},
    {"nombre": "presupuestoCumplido", "tipo": "nominal", "valores": ["NO", "SI"]},
    {"nombre": "trimestreInicio", "tipo": "nominal", "valores": ["Q1", "Q2", "Q3", "Q4"]},
]


def presupuesto_cumplido(fondos_asignados, fondos_recaudados):
    """SI cuando lo recaudado alcanza al menos el 90 % de lo asignado."""
    return "SI" if fondos_recaudados * 10 >= fondos_asignados * 9 else "NO"


def a_fila(registro):
    """Convierte un dict {atributo: valor} en la lista ordenada que usa el modelo."""
    fila = []
    for atributo in ATRIBUTOS:
        valor = registro[atributo["nombre"]]
        if atributo["tipo"] == "numerico":
            valor = float(valor)
        elif valor not in atributo["valores"]:
            raise ValueError(f"{atributo['nombre']}: valor no permitido '{valor}'")
        fila.append(valor)
    return fila


def cargar(ruta=RUTA_CSV):
    """Devuelve (filas, etiquetas) leídas del CSV."""
    filas, etiquetas = [], []
    with open(ruta, newline="", encoding="utf-8") as f:
        for registro in csv.DictReader(f):
            if registro[CLASE] not in CLASES:
                raise ValueError(f"{CLASE}: valor no permitido '{registro[CLASE]}'")
            filas.append(a_fila(registro))
            etiquetas.append(registro[CLASE])
    return filas, etiquetas


def exportar_arff(ruta_csv=RUTA_CSV, ruta_arff=RUTA_ARFF):
    """Escribe el dataset en formato ARFF para abrirlo directamente en Weka."""
    lineas = [f"@relation {RELACION}", ""]
    for atributo in ATRIBUTOS:
        tipo = "numeric" if atributo["tipo"] == "numerico" else "{" + ",".join(atributo["valores"]) + "}"
        lineas.append(f"@attribute {atributo['nombre']} {tipo}")
    lineas += [f"@attribute {CLASE} {{{','.join(CLASES)}}}", "", "@data"]
    with open(ruta_csv, newline="", encoding="utf-8") as f:
        lector = csv.reader(f)
        next(lector)
        lineas += [",".join(fila) for fila in lector]
    Path(ruta_arff).write_text("\n".join(lineas) + "\n", encoding="utf-8")
