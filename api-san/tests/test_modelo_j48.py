import json

import pytest

from modelo_j48 import datos, predictor
from modelo_j48.evaluacion import metricas, pliegues_estratificados
from modelo_j48.j48 import J48

# weather.numeric, el dataset de ejemplo que trae Weka.
CLIMA_ATRIBUTOS = [
    {"nombre": "outlook", "tipo": "nominal", "valores": ["sunny", "overcast", "rainy"]},
    {"nombre": "temperature", "tipo": "numerico"},
    {"nombre": "humidity", "tipo": "numerico"},
    {"nombre": "windy", "tipo": "nominal", "valores": ["TRUE", "FALSE"]},
]
CLIMA = [
    ("sunny", 85, 85, "FALSE", "no"), ("sunny", 80, 90, "TRUE", "no"), ("overcast", 83, 86, "FALSE", "yes"),
    ("rainy", 70, 96, "FALSE", "yes"), ("rainy", 68, 80, "FALSE", "yes"), ("rainy", 65, 70, "TRUE", "no"),
    ("overcast", 64, 65, "TRUE", "yes"), ("sunny", 72, 95, "FALSE", "no"), ("sunny", 69, 70, "FALSE", "yes"),
    ("rainy", 75, 80, "FALSE", "yes"), ("sunny", 75, 70, "TRUE", "yes"), ("overcast", 72, 90, "TRUE", "yes"),
    ("overcast", 81, 75, "FALSE", "yes"), ("rainy", 71, 91, "TRUE", "no"),
]
# Salida de `weka.classifiers.trees.J48 -C 0.25 -M 2` sobre ese dataset.
CLIMA_ARBOL_WEKA = """\
outlook = sunny
|   humidity <= 75: yes (2.0)
|   humidity > 75: no (3.0)
outlook = overcast: yes (4.0)
outlook = rainy
|   windy = TRUE: no (2.0)
|   windy = FALSE: yes (3.0)

Number of Leaves  : \t5

Size of the tree : \t8"""

PROYECTO = {
    "categoriaProyecto": "Educacion", "duracionDias": 120, "voluntariosAsignados": 15,
    "fondosAsignados": 12500000, "fondosRecaudados": 11875000,
    "estadoFundacion": "APROBADA", "trimestreInicio": "Q3",
}


def entrenar_clima():
    filas = [list(f[:4]) for f in CLIMA]
    return J48().entrenar(CLIMA_ATRIBUTOS, ["yes", "no"], filas, [f[4] for f in CLIMA]), filas


def test_reproduce_el_arbol_de_weka():
    modelo, filas = entrenar_clima()
    assert modelo.texto() == CLIMA_ARBOL_WEKA
    assert [modelo.predecir(f) for f in filas] == [f[4] for f in CLIMA]


def test_serializacion_conserva_el_modelo():
    modelo, filas = entrenar_clima()
    copia = J48.desde_dict(json.loads(json.dumps(modelo.a_dict())))
    assert copia.texto() == modelo.texto()
    assert [copia.explicar(f) for f in filas] == [modelo.explicar(f) for f in filas]


def test_sin_poda_el_arbol_no_es_menor():
    filas, etiquetas = datos.cargar()
    podado = J48().entrenar(datos.ATRIBUTOS, datos.CLASES, filas, etiquetas)
    completo = J48(podar=False).entrenar(datos.ATRIBUTOS, datos.CLASES, filas, etiquetas)
    assert completo.tamano() > podado.tamano()


def test_dataset_del_proyecto():
    filas, etiquetas = datos.cargar()
    assert len(filas) == 1000
    assert etiquetas.count("SI") == 710
    posicion = [a["nombre"] for a in datos.ATRIBUTOS].index
    for fila in filas:
        esperado = datos.presupuesto_cumplido(fila[posicion("fondosAsignados")], fila[posicion("fondosRecaudados")])
        assert fila[posicion("presupuestoCumplido")] == esperado


def test_artefacto_coincide_con_un_reentrenamiento():
    filas, etiquetas = datos.cargar()
    modelo = J48().entrenar(datos.ATRIBUTOS, datos.CLASES, filas, etiquetas)
    guardado = json.loads(predictor.RUTA_MODELO.read_text(encoding="utf-8"))
    assert guardado["modelo"] == modelo.a_dict()
    assert guardado["metricas"]["validacionCruzada10"]["exactitud"] > 0.8


def test_pliegues_y_metricas():
    etiquetas = ["SI"] * 70 + ["NO"] * 30
    pliegues = pliegues_estratificados(etiquetas, k=10)
    assert sorted(i for p in pliegues for i in p) == list(range(100))
    assert all(sum(etiquetas[i] == "NO" for i in p) == 3 for p in pliegues)
    m = metricas([[20, 10], [5, 65]], ["NO", "SI"])
    assert m["exactitud"] == 0.85
    assert m["porClase"]["NO"] == {"precision": 0.8, "sensibilidad": 0.6667, "f1": 0.7273, "instancias": 30}


def test_predictor():
    prediccion = predictor.predecir(PROYECTO)
    assert prediccion["clase"] == "SI"
    assert prediccion["presupuestoCumplido"] == "SI"
    assert prediccion["regla"] == ["presupuestoCumplido = SI", "estadoFundacion = APROBADA"]
    assert sum(prediccion["probabilidades"].values()) == pytest.approx(1)
    with pytest.raises(ValueError):
        predictor.predecir({**PROYECTO, "categoriaProyecto": "Deporte"})


def test_endpoint_prediccion(client):
    respuesta = client.post("/api/prediccion/exito-proyecto", json=PROYECTO)
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "exito": "SI",
        "probabilidad": 0.9143,
        "presupuestoCumplido": "SI",
        "regla": ["presupuestoCumplido = SI", "estadoFundacion = APROBADA"],
    }
    largo = {**PROYECTO, "fondosRecaudados": 5000000, "duracionDias": 200}
    assert client.post("/api/prediccion/exito-proyecto", json=largo).json()["exito"] == "NO"
    assert client.post("/api/prediccion/exito-proyecto", json={**PROYECTO, "trimestreInicio": "Q5"}).status_code == 422
    assert client.post("/api/prediccion/exito-proyecto", json={"duracionDias": 10}).status_code == 422


def test_endpoint_modelo(client):
    info = client.get("/api/prediccion/modelo").json()
    assert info["algoritmo"].startswith("J48")
    assert info["hojas"] == 35
    assert "modelo" not in info
