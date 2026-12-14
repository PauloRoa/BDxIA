# test_interfaz.py
# Pruebas de la interfaz web: la pagina se sirve con su politica de seguridad,
# los archivos estaticos responden, la ruta raiz no aparece en el esquema de la
# API y /docs sigue funcionando. No se llama al modelo.

from fastapi.testclient import TestClient

from api.main import app

cliente = TestClient(app)


def test_raiz_entrega_la_pagina_con_politica_de_seguridad():
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/html")
    assert 'id="formulario"' in respuesta.text
    # Sin esta cabecera el navegador aceptaria scripts en linea
    assert respuesta.headers["content-security-policy"] == "default-src 'self'"


def test_archivos_estaticos_responden():
    assert cliente.get("/static/app.js").status_code == 200
    assert cliente.get("/static/diagrama.js").status_code == 200
    assert cliente.get("/static/postgresql.png").status_code == 200
    assert cliente.get("/static/estilo.css").status_code == 200


def test_archivo_estatico_inexistente_usa_el_formato_de_error():
    respuesta = cliente.get("/static/no_existe.js")
    assert respuesta.status_code == 404
    # Mismo formato JSON que el resto de la API (R7)
    assert respuesta.json()["codigo"] == "no_encontrado"


def test_raiz_no_aparece_en_el_esquema_de_la_api():
    rutas = cliente.get("/openapi.json").json()["paths"]
    assert "/" not in rutas
    assert "/salud" in rutas
    assert "/propuestas" in rutas


def test_docs_sigue_disponible():
    assert cliente.get("/docs").status_code == 200