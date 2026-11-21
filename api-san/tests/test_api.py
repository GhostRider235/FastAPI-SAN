from datetime import datetime, timedelta

from bson import ObjectId
from bson.decimal128 import Decimal128

from app.config import database as db
from tests.conftest import token

HOY = datetime.now()
MES = HOY.strftime("%Y-%m")


def sembrar():
    manos, raices, pendiente = ObjectId(), ObjectId(), ObjectId()
    db.fundaciones.insert_many([
        {"_id": manos, "nombre": "Manos Unidas", "fondos": "12400000", "estado": "APROBADA"},
        {"_id": raices, "nombre": "Raíces Verdes", "fondos": Decimal128("9800000.50"), "estado": "APROBADA"},
        {"_id": pendiente, "nombre": "Nueva", "fondos": 0, "estado": "PENDIENTE"},
    ])
    biblioteca, taller = ObjectId(), ObjectId()
    db.proyectos.insert_many([
        {
            "_id": biblioteca, "nombre": "Biblioteca", "fundacionId": str(manos), "estado": "EN_CURSO",
            "fechaInicio": HOY - timedelta(days=30), "fechaFin": HOY + timedelta(days=30),
        },
        {
            "_id": taller, "nombre": "Taller", "fundacionId": str(manos), "estado": "PLANIFICACION",
            "fechaInicio": HOY + timedelta(days=10), "fechaFin": HOY + timedelta(days=90),
        },
    ])
    ana, luis = ObjectId(), ObjectId()
    db.usuarios.insert_many([{"_id": ana, "nombre": "Ana"}, {"_id": luis, "nombre": "Luis"}])
    db.voluntarios.insert_many([
        {"usuarioId": str(ana), "proyectoId": str(biblioteca), "fundacionId": str(manos), "estado": "ACTIVO"},
        {"usuarioId": str(ana), "proyectoId": str(taller), "fundacionId": str(manos), "estado": "COMPLETADO"},
        {"usuarioId": str(luis), "proyectoId": str(biblioteca), "fundacionId": str(manos), "estado": "PAUSADO"},
    ])
    db.donaciones.insert_many([
        {"usuarioId": str(ana), "fundacionId": str(raices), "proyectoId": "x", "monto": "50000", "fecha": HOY},
        {"usuarioId": str(ana), "fundacionId": str(manos), "proyectoId": str(biblioteca), "monto": 20000.0,
         "fecha": HOY - timedelta(days=1)},
        {"usuarioId": str(luis), "fundacionId": str(manos), "proyectoId": str(biblioteca), "monto": 1000,
         "fecha": HOY - timedelta(days=900)},
    ])
    db.horas.insert_many([
        {"usuarioId": str(ana), "horas": 14, "fecha": HOY},
        {"usuarioId": str(ana), "horas": 8, "fecha": HOY - timedelta(days=900)},
    ])
    return str(manos), str(ana)


def test_dashboard_general(client):
    sembrar()
    base = "/api/dashboard/admin"
    assert client.get(f"{base}/resumen").json() == {
        "fondosRecaudados": 22200000.5,
        "donacionesTotales": 3,
        "fundacionesAprobadas": 2,
        "voluntariosActivos": 1,
    }
    assert client.get(f"{base}/top-fundaciones?limit=1").json() == [
        {"nombre": "Manos Unidas", "fondos": 12400000}
    ]
    assert client.get(f"{base}/estado-fundaciones").json() == [
        {"estado": "APROBADA", "cantidad": 2},
        {"estado": "PENDIENTE", "cantidad": 1},
        {"estado": "RECHAZADA", "cantidad": 0},
    ]
    meses = client.get(f"{base}/donaciones-por-mes?meses=3").json()
    assert len(meses) == 3
    assert meses[-1]["mes"] == MES
    assert sum(m["total"] for m in meses) == 70000


def test_mi_fundacion(client):
    manos, _ = sembrar()
    base = f"/api/dashboard/fundacion/{manos}"
    assert client.get(f"{base}/resumen").json() == {
        "fondosRecaudados": 12400000,
        "donacionesRecibidas": 2,
        "proyectosActivos": 1,
        "voluntariosInscritos": 2,
    }
    assert client.get(f"{base}/voluntarios-por-estado").json() == [
        {"estado": "ACTIVO", "cantidad": 1},
        {"estado": "PAUSADO", "cantidad": 1},
        {"estado": "COMPLETADO", "cantidad": 1},
    ]
    proyectos = client.get(f"{base}/proyectos").json()
    # Lo de siempre (nombre, estado, avance)...
    assert [(p["nombre"], p["estado"], p["avance"]) for p in proyectos] == [
        ("Biblioteca", "EN_CURSO", 50),
        ("Taller", "PLANIFICACION", 0),
    ]
    # ...y ahora también lo necesario para editarlos o eliminarlos desde la app.
    assert all(p["id"] for p in proyectos)
    assert {"descripcion", "fechaInicio", "fechaFin", "recibirDonaciones"} <= set(proyectos[0])


def test_mi_actividad(client):
    _, ana = sembrar()
    base = f"/api/dashboard/voluntario/{ana}"
    assert client.get(f"{base}/resumen").json() == {
        "horasVoluntariado": 22,
        "proyectosActivos": 1,
        "donacionesRealizadas": 2,
        "fundacionesApoyadas": 2,
        "estado": "ACTIVO",
    }
    horas = client.get(f"{base}/horas-por-mes").json()
    assert len(horas) == 6
    assert horas[-1] == {"mes": MES, "horas": 14}
    mios = client.get(f"{base}/proyectos").json()
    assert [(p["nombre"], p["fundacion"], p["rol"], p["estado"]) for p in mios] == [
        ("Biblioteca", "Manos Unidas", "Voluntario", "ACTIVO"),
        ("Taller", "Manos Unidas", "Voluntario", "COMPLETADO"),
    ]
    assert all(p["id"] for p in mios)
    assert client.get(f"{base}/donaciones-recientes?limit=1").json() == [
        {"fecha": HOY.strftime("%Y-%m-%d"), "monto": 50000, "fundacion": "Raíces Verdes"}
    ]


def test_catalogo_de_proyectos(client, anonimo):
    sembrar()
    catalogo = client.get("/api/proyectos").json()
    assert [(p["nombre"], p["fundacion"], p["estado"], p["avance"], p["miEstado"]) for p in catalogo] == [
        ("Biblioteca", "Manos Unidas", "EN_CURSO", 50, None),
        ("Taller", "Manos Unidas", "PLANIFICACION", 0, None),
    ]
    assert all(p["id"] for p in catalogo)
    # Un voluntario (sin ser admin ni dueño de la fundación) también puede verlo.
    voluntario = {"Authorization": f"Bearer {token('VOLUNTARIO', 'ana-1')}"}
    assert client.get("/api/proyectos", headers=voluntario).status_code == 200
    # Sin token no.
    assert anonimo.get("/api/proyectos").status_code == 401


def test_base_vacia_e_ids_inexistentes(client):
    assert client.get("/api/dashboard/admin/resumen").json()["fondosRecaudados"] == 0
    assert client.get("/api/dashboard/admin/top-fundaciones").json() == []
    assert client.get("/api/dashboard/fundacion/abc/resumen").status_code == 404
    assert client.get(f"/api/dashboard/voluntario/{ObjectId()}/proyectos").status_code == 404
