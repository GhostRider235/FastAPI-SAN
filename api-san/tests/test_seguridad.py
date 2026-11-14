from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import seguridad as cfg
from tests.conftest import token

ADMIN = "/api/dashboard/admin/resumen"
PRED = {
    "categoriaProyecto": "Educacion", "duracionDias": 120, "voluntariosAsignados": 15,
    "fondosAsignados": 12500000, "fondosRecaudados": 11875000,
    "estadoFundacion": "APROBADA", "trimestreInicio": "Q3",
}


def con(rol, sub="u1", fundacion=None):
    return {"Authorization": f"Bearer {token(rol, sub, fundacion)}"}


def test_raiz_es_publica(anonimo):
    assert anonimo.get("/").status_code == 200


@pytest.mark.parametrize("ruta", [ADMIN, "/api/dashboard/fundacion/f1/resumen",
                                  "/api/dashboard/voluntario/u1/resumen", "/api/prediccion/modelo"])
def test_sin_token_401(anonimo, ruta):
    r = anonimo.get(ruta)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_token_basura_401(anonimo):
    assert anonimo.get(ADMIN, headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_firma_incorrecta_401(anonimo):
    malo = jwt.encode({"sub": "x", "rol": "ADMIN", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                      "otro-secreto-distinto-y-largo-0123456789", algorithm="HS256")
    assert anonimo.get(ADMIN, headers={"Authorization": f"Bearer {malo}"}).status_code == 401


def test_token_expirado_401(anonimo):
    viejo = jwt.encode({"sub": "x", "rol": "ADMIN", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                       cfg.JWT_SECRET, algorithm="HS256")
    r = anonimo.get(ADMIN, headers={"Authorization": f"Bearer {viejo}"})
    assert r.status_code == 401 and "expiró" in r.json()["detail"]


def test_alg_none_rechazado(anonimo):
    sin_firma = jwt.encode({"sub": "x", "rol": "ADMIN", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                           None, algorithm="none")
    assert anonimo.get(ADMIN, headers={"Authorization": f"Bearer {sin_firma}"}).status_code == 401


def test_token_sin_exp_401(anonimo):
    t = jwt.encode({"sub": "x", "rol": "ADMIN"}, cfg.JWT_SECRET, algorithm="HS256")
    assert anonimo.get(ADMIN, headers={"Authorization": f"Bearer {t}"}).status_code == 401


def test_dashboard_admin_solo_admin(anonimo):
    assert anonimo.get(ADMIN, headers=con("ADMIN")).status_code == 200
    assert anonimo.get(ADMIN, headers=con("VOLUNTARIO")).status_code == 403
    assert anonimo.get(ADMIN, headers=con("FUNDACION", fundacion="f1")).status_code == 403


def test_rol_con_prefijo_spring(anonimo, monkeypatch):
    t = jwt.encode({"sub": "x", "rol": ["ROLE_admin"], "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                   cfg.JWT_SECRET, algorithm="HS256")
    assert anonimo.get(ADMIN, headers={"Authorization": f"Bearer {t}"}).status_code == 200


def test_fundacion_solo_la_suya(client, anonimo):
    from tests.test_api import sembrar
    fid, _ = sembrar()
    base = f"/api/dashboard/fundacion/{fid}/resumen"
    assert anonimo.get(base, headers=con("FUNDACION", fundacion=fid)).status_code == 200
    assert anonimo.get(base, headers=con("FUNDACION", fundacion="otra")).status_code == 403
    assert anonimo.get(base, headers=con("VOLUNTARIO")).status_code == 403
    assert anonimo.get(base, headers=con("ADMIN")).status_code == 200


def test_voluntario_solo_lo_suyo(client, anonimo):
    from tests.test_api import sembrar
    _, uid = sembrar()
    base = f"/api/dashboard/voluntario/{uid}/resumen"
    assert anonimo.get(base, headers=con("VOLUNTARIO", sub=uid)).status_code == 200
    assert anonimo.get(base, headers=con("VOLUNTARIO", sub="otro")).status_code == 403
    assert anonimo.get(base, headers=con("ADMIN")).status_code == 200


def test_prediccion_cualquier_usuario_autenticado(anonimo):
    assert anonimo.post("/api/prediccion/exito-proyecto", json=PRED).status_code == 401
    r = anonimo.post("/api/prediccion/exito-proyecto", json=PRED, headers=con("VOLUNTARIO"))
    assert r.status_code == 200 and r.json()["exito"] == "SI"


def test_sin_secreto_configurado_503(anonimo, monkeypatch):
    cabeceras = con("ADMIN")
    monkeypatch.setattr(cfg, "JWT_SECRET", "")
    assert anonimo.get(ADMIN, headers=cabeceras).status_code == 503
