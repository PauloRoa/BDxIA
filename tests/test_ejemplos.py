# test_ejemplos.py
# Pruebas de los ejemplos de /docs: cumplen el esquema de la API, el script SQL
# del ejemplo es el que genera el generador y /docs los publica.

from api.ejemplos import EJEMPLO_PROPUESTA, EJEMPLO_SALUD
from api.main import app
from src.esquemas import Borrador, Salud
from src.generador_sql import generar_script


def test_ejemplo_de_propuesta_cumple_el_esquema():
    Borrador.model_validate(EJEMPLO_PROPUESTA)


def test_script_del_ejemplo_coincide_con_el_generador():
    borrador = Borrador.model_validate(EJEMPLO_PROPUESTA)
    assert generar_script(borrador.tablas) == EJEMPLO_PROPUESTA["script_sql"]


def test_ejemplo_de_salud_cumple_el_esquema():
    Salud.model_validate(EJEMPLO_SALUD)


def test_docs_publican_los_ejemplos_del_200():
    rutas = app.openapi()["paths"]
    propuesta = rutas["/propuestas"]["post"]["responses"]["200"]["content"]["application/json"]
    salud = rutas["/salud"]["get"]["responses"]["200"]["content"]["application/json"]
    assert propuesta["example"] == EJEMPLO_PROPUESTA
    assert salud["example"] == EJEMPLO_SALUD