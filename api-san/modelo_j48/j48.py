"""Árbol de decisión J48 (C4.5 revisión 8) en Python puro.

Sigue paso a paso la implementación de Weka (weka.classifiers.trees.J48) con
sus opciones por defecto, `-C 0.25 -M 2`:

- Atributos nominales: una rama por valor. Numéricos: corte binario `<= umbral`.
- Se elige el atributo con mayor razón de ganancia entre los que tienen una
  ganancia de información al menos igual al promedio.
- Los cortes numéricos se penalizan con la corrección MDL.
- Poda pesimista con factor de confianza, reemplazo y elevación de subárboles.

No maneja valores faltantes ni pesos: el dataset del proyecto no los tiene.
"""

import math
from bisect import bisect_right
from statistics import NormalDist

EPS = 1e-6
LOG2 = math.log(2)


def _xlogx(n):
    return n * math.log(n) if n >= EPS else 0.0


def _entropia(conteos):
    """Entropía de una distribución de clases, en bits totales (sin dividir por n)."""
    return (_xlogx(sum(conteos)) - sum(_xlogx(c) for c in conteos)) / LOG2


def _ganancia(bolsas, entropia_previa, total):
    numerador = entropia_previa - sum(_entropia(b) for b in bolsas)
    return 0.0 if abs(numerador) < EPS else numerador / total


def _razon_ganancia(bolsas, ganancia, total):
    info_corte = (_xlogx(total) - sum(_xlogx(sum(b)) for b in bolsas)) / LOG2
    return 0.0 if abs(info_corte) < EPS else ganancia / (info_corte / total)


def _mayoritaria(dist):
    """Índice de la clase más frecuente (la primera si hay empate, como Weka)."""
    mejor = 0
    for i, c in enumerate(dist):
        if c - dist[mejor] > EPS:
            mejor = i
    return mejor


def _errores_extra(n, e, confianza):
    """Errores adicionales esperados según la cota pesimista de C4.5 (Stats.addErrs)."""
    if e < 1:
        base = n * (1 - confianza ** (1 / n))
        return base if e == 0 else base + e * (_errores_extra(n, 1, confianza) - base)
    if e + 0.5 >= n:
        return max(n - e, 0)
    z = NormalDist().inv_cdf(1 - confianza)
    f = (e + 0.5) / n
    r = (f + z * z / (2 * n) + z * math.sqrt(f / n - f * f / n + z * z / (4 * n * n))) / (1 + z * z / n)
    return r * n - e


class Nodo:
    __slots__ = ("atributo", "datos", "dist", "hijos", "umbral")

    def __init__(self, dist, atributo=None, umbral=None, hijos=None):
        self.dist = dist
        self.atributo = atributo
        self.umbral = umbral
        self.hijos = hijos or []
        self.datos = None  # instancias de entrenamiento; solo se usan durante la poda

    @property
    def es_hoja(self):
        return not self.hijos

    def a_hoja(self):
        self.atributo = self.umbral = None
        self.hijos = []


class J48:
    def __init__(self, confianza=0.25, min_obj=2, podar=True, elevar_subarbol=True):
        if not 0 < confianza <= 0.5:
            raise ValueError("confianza debe estar en (0, 0.5]")
        self.confianza = confianza
        self.min_obj = min_obj
        self.podar = podar
        self.elevar_subarbol = elevar_subarbol
        self.atributos = []
        self.clases = []
        self.raiz = None

    # ------------------------------------------------------------------ entrenamiento

    def entrenar(self, atributos, clases, filas, etiquetas):
        """`atributos`: [{"nombre", "tipo": "nominal"|"numerico", "valores"?}].
        `filas`: una lista de valores por instancia, en el orden de `atributos`.
        `etiquetas`: la clase de cada instancia, como texto."""
        self.atributos = atributos
        self.clases = list(clases)
        self._indice = [
            {v: i for i, v in enumerate(a["valores"])} if a["tipo"] == "nominal" else None for a in atributos
        ]
        indice_clase = {c: i for i, c in enumerate(self.clases)}
        datos = [(fila, indice_clase[y]) for fila, y in zip(filas, etiquetas, strict=True)]
        self._total = len(datos)
        self._valores = [
            sorted({d[0][i] for d in datos}) if a["tipo"] == "numerico" else None for i, a in enumerate(atributos)
        ]
        self.raiz = self._construir(datos)
        if self.podar:
            self._colapsar(self.raiz)
            self._podar(self.raiz)
        self._soltar_datos(self.raiz)
        return self

    def _dist(self, datos):
        dist = [0] * len(self.clases)
        for _, y in datos:
            dist[y] += 1
        return dist

    def _construir(self, datos):
        nodo = Nodo(self._dist(datos))
        nodo.datos = datos
        corte = self._seleccionar(datos, nodo.dist)
        if corte:
            nodo.atributo, nodo.umbral = corte
            nodo.hijos = [self._construir(parte) for parte in self._partir(nodo, datos)]
        return nodo

    def _rama(self, nodo, fila):
        valor = fila[nodo.atributo]
        if nodo.umbral is None:
            return self._indice[nodo.atributo][valor]
        return 0 if valor <= nodo.umbral else 1

    def _partir(self, nodo, datos):
        ramas = 2 if nodo.umbral is not None else len(self.atributos[nodo.atributo]["valores"])
        partes = [[] for _ in range(ramas)]
        for d in datos:
            partes[self._rama(nodo, d[0])].append(d)
        return partes

    def _seleccionar(self, datos, dist):
        """Devuelve (atributo, umbral) del mejor corte, o None si el nodo es hoja."""
        total = len(datos)
        if total < 2 * self.min_obj or total == max(dist):
            return None
        entropia = _entropia(dist)
        candidatos = []
        for i, atributo in enumerate(self.atributos):
            if atributo["tipo"] == "nominal":
                c = self._corte_nominal(i, datos, entropia)
                # Weka excluye del promedio los nominales con demasiados valores.
                cuenta = c and len(atributo["valores"]) < 0.3 * self._total
            else:
                c = self._corte_numerico(i, datos, dist, entropia)
                cuenta = bool(c)
            if c:
                candidatos.append((i, *c, cuenta))
        en_promedio = [c[1] for c in candidatos if c[4]]
        if not en_promedio:
            return None
        promedio = sum(en_promedio) / len(en_promedio)
        mejor, mejor_razon = None, 0.0
        for i, ganancia, razon, umbral, _ in candidatos:
            if ganancia >= promedio - 1e-3 and razon - mejor_razon > EPS:
                mejor, mejor_razon = (i, umbral), razon
        if mejor and mejor[1] is not None:
            # El umbral se ajusta al mayor valor del dataset completo que no lo supere.
            valores = self._valores[mejor[0]]
            mejor = (mejor[0], valores[bisect_right(valores, mejor[1]) - 1])
        return mejor

    def _corte_nominal(self, i, datos, entropia):
        indice = self._indice[i]
        bolsas = [[0] * len(self.clases) for _ in indice]
        for fila, y in datos:
            bolsas[indice[fila[i]]][y] += 1
        if sum(1 for b in bolsas if sum(b) >= self.min_obj) < 2:
            return None
        ganancia = _ganancia(bolsas, entropia, len(datos))
        return ganancia, _razon_ganancia(bolsas, ganancia, len(datos)), None

    def _corte_numerico(self, i, datos, dist, entropia):
        total = len(datos)
        min_corte = min(max(0.1 * total / len(self.clases), self.min_obj), 25)
        if total < 2 * min_corte:
            return None
        orden = sorted(datos, key=lambda d: d[0][i])
        izq, der = [0] * len(self.clases), list(dist)
        mejor, mejor_bolsas, posicion, cortes, ultimo = 0.0, None, -1, 0, 0
        for sig in range(1, total):
            if orden[sig - 1][0][i] + 1e-5 < orden[sig][0][i]:
                for _, y in orden[ultimo:sig]:
                    izq[y] += 1
                    der[y] -= 1
                if sig > min_corte - EPS and total - sig > min_corte - EPS:
                    ganancia = _ganancia((izq, der), entropia, total)
                    if ganancia - mejor > EPS:
                        mejor, mejor_bolsas, posicion = ganancia, (list(izq), list(der)), sig - 1
                    cortes += 1
                ultimo = sig
        if cortes == 0 or mejor_bolsas is None:
            return None
        mejor -= math.log2(cortes) / total  # corrección MDL
        if mejor <= EPS:
            return None
        a, b = orden[posicion][0][i], orden[posicion + 1][0][i]
        umbral = (a + b) / 2
        if umbral == b:
            umbral = a
        return mejor, _razon_ganancia(mejor_bolsas, mejor, total), umbral

    # ------------------------------------------------------------------ poda

    def _errores_hoja(self, dist):
        total = sum(dist)
        if total == 0:
            return 0.0
        errores = total - dist[_mayoritaria(dist)]
        return errores + _errores_extra(total, errores, self.confianza)

    def _errores_arbol(self, nodo):
        if nodo.es_hoja:
            return self._errores_hoja(nodo.dist)
        return sum(self._errores_arbol(h) for h in nodo.hijos)

    def _errores_rama(self, nodo, datos):
        """Errores estimados del subárbol `nodo` si recibiera las instancias `datos`."""
        if nodo.es_hoja:
            return self._errores_hoja(self._dist(datos))
        return sum(self._errores_rama(h, parte) for h, parte in zip(nodo.hijos, self._partir(nodo, datos)))

    def _errores_entrenamiento(self, nodo):
        if nodo.es_hoja:
            return sum(nodo.dist) - nodo.dist[_mayoritaria(nodo.dist)]
        return sum(self._errores_entrenamiento(h) for h in nodo.hijos)

    def _colapsar(self, nodo):
        """Convierte en hoja todo subárbol que no reduce el error de entrenamiento."""
        if nodo.es_hoja:
            return
        errores_hoja = sum(nodo.dist) - nodo.dist[_mayoritaria(nodo.dist)]
        if self._errores_entrenamiento(nodo) >= errores_hoja - 1e-3:
            nodo.a_hoja()
        else:
            for hijo in nodo.hijos:
                self._colapsar(hijo)

    def _podar(self, nodo):
        if nodo.es_hoja:
            return
        for hijo in nodo.hijos:
            self._podar(hijo)
        mayor = 0  # rama con más instancias (la última si hay empate, como Weka)
        for i, hijo in enumerate(nodo.hijos):
            if sum(hijo.dist) >= sum(nodo.hijos[mayor].dist):
                mayor = i
        errores_rama = self._errores_rama(nodo.hijos[mayor], nodo.datos) if self.elevar_subarbol else math.inf
        errores_hoja = self._errores_hoja(nodo.dist)
        errores_arbol = self._errores_arbol(nodo)
        if errores_hoja - (errores_arbol + 0.1) < EPS and errores_hoja - (errores_rama + 0.1) < EPS:
            nodo.a_hoja()
        elif errores_rama - (errores_arbol + 0.1) < EPS:
            rama = nodo.hijos[mayor]
            nodo.atributo, nodo.umbral, nodo.hijos = rama.atributo, rama.umbral, rama.hijos
            self._redistribuir(nodo, nodo.datos)
            self._podar(nodo)

    def _redistribuir(self, nodo, datos):
        nodo.dist, nodo.datos = self._dist(datos), datos
        if not nodo.es_hoja:
            for hijo, parte in zip(nodo.hijos, self._partir(nodo, datos)):
                self._redistribuir(hijo, parte)

    def _soltar_datos(self, nodo):
        nodo.datos = None
        for hijo in nodo.hijos:
            self._soltar_datos(hijo)

    # ------------------------------------------------------------------ predicción

    def _condicion(self, nodo, rama):
        nombre = self.atributos[nodo.atributo]["nombre"]
        if nodo.umbral is None:
            return f"{nombre} = {self.atributos[nodo.atributo]['valores'][rama]}"
        umbral = f"{nodo.umbral:.6f}".rstrip("0").rstrip(".")
        return f"{nombre} {'<=' if rama == 0 else '>'} {umbral}"

    def explicar(self, fila):
        """Devuelve (probabilidades por clase, condiciones recorridas hasta la hoja)."""
        if self.raiz is None:
            raise RuntimeError("El modelo no está entrenado")
        nodo, camino = self.raiz, []
        while not nodo.es_hoja:
            rama = self._rama(nodo, fila)
            camino.append(self._condicion(nodo, rama))
            hijo = nodo.hijos[rama]
            if sum(hijo.dist) == 0:  # hoja sin instancias: decide la distribución del padre
                break
            nodo = hijo
        total = sum(nodo.dist)
        return [c / total for c in nodo.dist], camino

    def predecir(self, fila):
        probabilidades, _ = self.explicar(fila)
        return self.clases[_mayoritaria(probabilidades)]

    # ------------------------------------------------------------------ inspección

    def hojas(self, nodo=None):
        nodo = nodo or self.raiz
        return 1 if nodo.es_hoja else sum(self.hojas(h) for h in nodo.hijos)

    def tamano(self, nodo=None):
        nodo = nodo or self.raiz
        return 1 + sum(self.tamano(h) for h in nodo.hijos)

    def texto(self):
        """El árbol en el mismo formato que imprime Weka."""
        lineas = []

        def hoja(nodo, padre):
            dist = nodo.dist if sum(nodo.dist) else padre.dist
            total, errores = sum(nodo.dist), sum(nodo.dist) - nodo.dist[_mayoritaria(dist)]
            cuenta = f"{total:.1f}/{errores:.1f}" if errores else f"{total:.1f}"
            return f": {self.clases[_mayoritaria(dist)]} ({cuenta})"

        def recorrer(nodo, nivel):
            for rama, hijo in enumerate(nodo.hijos):
                linea = "|   " * nivel + self._condicion(nodo, rama)
                if hijo.es_hoja:
                    lineas.append(linea + hoja(hijo, nodo))
                else:
                    lineas.append(linea)
                    recorrer(hijo, nivel + 1)

        if self.raiz.es_hoja:
            lineas.append(hoja(self.raiz, self.raiz))
        else:
            recorrer(self.raiz, 0)
        lineas += ["", f"Number of Leaves  : \t{self.hojas()}", "", f"Size of the tree : \t{self.tamano()}"]
        return "\n".join(lineas)

    # ------------------------------------------------------------------ serialización

    def a_dict(self):
        def nodo_a_dict(nodo):
            d = {"dist": nodo.dist}
            if not nodo.es_hoja:
                d.update(atributo=nodo.atributo, umbral=nodo.umbral, hijos=[nodo_a_dict(h) for h in nodo.hijos])
            return d

        return {
            "parametros": {"confianza": self.confianza, "min_obj": self.min_obj, "podar": self.podar,
                           "elevar_subarbol": self.elevar_subarbol},
            "atributos": self.atributos,
            "clases": self.clases,
            "arbol": nodo_a_dict(self.raiz),
        }

    @classmethod
    def desde_dict(cls, d):
        def dict_a_nodo(n):
            return Nodo(n["dist"], n.get("atributo"), n.get("umbral"), [dict_a_nodo(h) for h in n.get("hijos", [])])

        modelo = cls(**d["parametros"])
        modelo.atributos, modelo.clases = d["atributos"], d["clases"]
        modelo._indice = [
            {v: i for i, v in enumerate(a["valores"])} if a["tipo"] == "nominal" else None for a in modelo.atributos
        ]
        modelo.raiz = dict_a_nodo(d["arbol"])
        return modelo
