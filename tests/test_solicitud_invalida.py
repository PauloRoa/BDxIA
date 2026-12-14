# test_solicitud_invalida.py
# Prueba que un cuerpo ilegible (bytes que no son UTF-8, como el que envia curl
# desde Git Bash con tildes) responda con su propio error y no se confunda con
# una inyeccion bloqueada.

from fastapi.testclient import TestClient

from api import errores
from api.main import app

cliente = TestClient(app)


def test_cuerpo_con_bytes_invalidos_no_se_confunde_con_inyeccion():
    respuesta = cliente.post(
        "/propuestas",
        content=b'{"descripcion": "citas con m\xe9dicos"}',
        headers={"Content-Type": "application/json"},
    )
    assert respuesta.status_code == 400
    cuerpo = respuesta.json()
    assert cuerpo["codigo"] == "solicitud_invalida"
    assert cuerpo["mensaje"] == errores.MENSAJE_SOLICITUD_INVALIDA


def test_docs_documentan_los_dos_casos_del_400():
    ejemplos = app.openapi()["paths"]["/propuestas"]["post"]["responses"]["400"][
        "content"
    ]["application/json"]["examples"]
    assert set(ejemplos) == {"entrada_bloqueada", "solicitud_invalida"}