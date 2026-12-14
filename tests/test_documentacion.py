# test_documentacion.py
# Prueba que /docs muestre un ejemplo propio por cada error documentado y que
# esos ejemplos coincidan con lo que la API responde de verdad.

from fastapi.testclient import TestClient

from api.main import app

cliente = TestClient(app)


def ejemplos_de(ruta, metodo, estado):
    esquema = app.openapi()
    respuesta = esquema["paths"][ruta][metodo]["responses"][estado]
    return respuesta["content"]["application/json"]["examples"]


def test_cada_error_documentado_tiene_ejemplos():
    for estado in ("400", "405", "422", "500", "502", "503"):
        assert ejemplos_de("/propuestas", "post", estado)


def test_el_estado_502_documenta_sus_dos_codigos():
    ejemplos = ejemplos_de("/propuestas", "post", "502")
    assert set(ejemplos) == {"respuesta_invalida", "modelo_no_disponible"}


def test_ejemplo_405_coincide_con_la_respuesta_real():
    ejemplo = ejemplos_de("/propuestas", "post", "405")["metodo_no_permitido"]["value"]
    real = cliente.get("/propuestas")
    assert real.status_code == 405
    assert real.json() == ejemplo


def test_ejemplo_422_coincide_con_la_respuesta_real():
    ejemplo = ejemplos_de("/propuestas", "post", "422")["entrada_invalida"]["value"]
    real = cliente.post("/propuestas", json={})
    assert real.status_code == 422
    assert real.json()["codigo"] == ejemplo["codigo"]
    assert real.json()["mensaje"] == ejemplo["mensaje"]