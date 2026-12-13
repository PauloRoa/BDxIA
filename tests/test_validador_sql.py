# test_validador_sql.py
# Pruebas del validador de PostgreSQL con una conexion simulada: no se necesita una
# base real. Se comprueba cada resultado posible y que los cambios siempre se deshagan.

import psycopg
from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from api.main import app
from src import cadena, logica, validador_sql
from src.esquemas import Columna, Tabla
from src.validador_sql import validar_script, validar_tablas

SCRIPT = "CREATE TABLE a (id SERIAL, PRIMARY KEY (id));"


class ConexionFalsa:
    def __init__(self, error=None):
        self.error = error
        self.sentencias = []
        self.rollbacks = 0
        self.cerrada = False

    def execute(self, script):
        self.sentencias.append(script)
        if self.error:
            raise self.error

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.cerrada = True


def tabla_simple():
    return Tabla(nombre="a", columnas=[Columna(nombre="id", tipo="SERIAL", clave_primaria=True)])


def test_script_aceptado_es_valido_y_se_deshace():
    conexion = ConexionFalsa()
    resultado = validar_script(SCRIPT, lambda: conexion)
    assert resultado.estado == "valida"
    assert conexion.sentencias == [SCRIPT]
    assert conexion.rollbacks == 1 and conexion.cerrada


def test_script_rechazado_por_postgresql_es_invalido_y_se_deshace():
    conexion = ConexionFalsa(error=psycopg.errors.UndefinedTable('relation "b" does not exist'))
    resultado = validar_script(SCRIPT, lambda: conexion)
    assert resultado.estado == "invalida"
    assert "does not exist" in resultado.detalle
    assert conexion.rollbacks == 1 and conexion.cerrada


def test_script_demasiado_lento_no_es_un_veredicto():
    conexion = ConexionFalsa(error=psycopg.errors.QueryCanceled("timeout"))
    assert validar_script(SCRIPT, lambda: conexion).estado == "no_ejecutada"


def test_base_caida_deja_la_validacion_como_no_ejecutada():
    def sin_base():
        raise psycopg.OperationalError("no responde")

    resultado = validar_script(SCRIPT, sin_base)
    assert resultado.estado == "no_ejecutada"
    assert "no responde" not in resultado.detalle


def test_sin_script_no_se_abre_ninguna_conexion():
    def no_debe_llamarse():
        raise AssertionError("no debia conectarse")

    assert validar_script("", no_debe_llamarse).estado == "no_ejecutada"


def test_tablas_validas_devuelven_script_y_resultado():
    conexion = ConexionFalsa()
    script, resultado = validar_tablas([tabla_simple()], lambda: conexion)
    assert "CREATE TABLE a (" in script
    assert resultado.estado == "valida"


def test_tablas_no_seguras_no_llegan_a_la_base():
    def no_debe_llamarse():
        raise AssertionError("no debia conectarse")

    tabla = Tabla(nombre="a; DROP TABLE x", columnas=[Columna(nombre="id", tipo="INTEGER", clave_primaria=True)])
    script, resultado = validar_tablas([tabla], no_debe_llamarse)
    assert script == ""
    assert resultado.estado == "invalida"
    assert "DROP" not in resultado.detalle


def test_en_las_pruebas_la_conexion_real_esta_bloqueada():
    # El conftest reemplaza la conexion: ninguna prueba toca una base de verdad
    try:
        validador_sql.conectar()
    except psycopg.OperationalError:
        pass
    else:
        raise AssertionError("la conexion deberia estar bloqueada")


class BuscadorFalso:
    def invoke(self, consulta):
        return [Document(page_content="Una clave foranea apunta a otra tabla.", metadata={"fuente": "clave_foranea.md"})]


def test_la_api_devuelve_el_script_y_la_validacion(monkeypatch):
    respuesta_modelo = (
        '{"tablas": [{"nombre": "clientes", "columnas": '
        '[{"nombre": "id", "tipo": "SERIAL", "clave_primaria": true, "obligatorio": true}]}], "fuentes": [1]}'
    )
    modelo = GenericFakeChatModel(messages=iter([AIMessage(content=respuesta_modelo)]))
    monkeypatch.setattr(
        logica, "obtener_componentes", lambda: (BuscadorFalso(), cadena.armar_cadena(modelo))
    )
    # Con una conexion simulada que acepta el script, la validacion queda como valida
    monkeypatch.setattr(validador_sql, "conectar", lambda: ConexionFalsa())

    cuerpo = TestClient(app).post("/propuestas", json={"descripcion": "Una tienda vende productos"}).json()

    assert "CREATE TABLE clientes (" in cuerpo["script_sql"]
    assert cuerpo["validacion"] == {"estado": "valida", "detalle": None}