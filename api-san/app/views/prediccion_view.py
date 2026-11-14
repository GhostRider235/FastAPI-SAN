def prediccion_view(prediccion):
    return {
        "exito": prediccion["clase"],
        "probabilidad": round(prediccion["probabilidad"], 4),
        "presupuestoCumplido": prediccion["presupuestoCumplido"],
        "regla": prediccion["regla"],
    }
