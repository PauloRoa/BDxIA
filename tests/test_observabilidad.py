# test_observabilidad.py
# Pruebas de R12: cada consulta deja una linea en consultas.jsonl con fecha, pregunta,
# latencia por etapa, tokens y costo estimado. Los eventos no llevan la pregunta.

import json

import pytest
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from src import cadena, logica, observabilidad

PREGUNTA = "Una tienda vende productos a clientes"
JSON_CON_CITA_INEXISTENTE = (
    '{"tablas": [{"nombre": "clientes", "columnas": '
    '[{"nombre": "id", "tipo": "SERIAL", "clave_primaria": true}]}], "fuentes": [1, 9]}'
)


class BuscadorFalso:
    def invoke(self, consulta):
        return [Document(page_content="Una clave foranea apunta a otra tabla.", metadata={"fuente": "clave_foranea.md"})]


def leer(nombre):
    ruta = observabilidad.CARPETA_LOGS / nombre
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()]


def test_costo_con_los_precios_del_proveedor():
    assert observabilidad.calcular_costo_tokens(0, 0) == 0
    assert observabilidad.calcular_costo_tokens(1_000_000, 1_000_000) == 1.75
    assert observabilidad.calcular_costo_tokens(594, 586) == 0.001027


def test_medir_guarda_los_milisegundos_incluso_si_falla():
    tiempos = {}
    with pytest.raises(RuntimeError):
        with observabilidad.medir(tiempos, "etapa"):
            raise RuntimeError
    assert tiempos["etapa"] >= 0


def test_consulta_registrada_con_todos_los_campos_de_r12(monkeypatch):
    mensaje = AIMessage(
        content=JSON_CON_CITA_INEXISTENTE,
        usage_metadata={"input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
    )
    modelo = GenericFakeChatModel(messages=iter([mensaje]))
    monkeypatch.setattr(
        logica, "obtener_componentes", lambda: (BuscadorFalso(), cadena.armar_cadena(modelo))
    )

    logica.generar_borrador(PREGUNTA)

    (registro,) = leer("consultas.jsonl")
    assert set(registro) == {"fecha", "pregunta", "latencia_ms", "tokens_entrada", "tokens_salida", "costo_usd"}
    assert registro["pregunta"] == PREGUNTA
    assert set(registro["latencia_ms"]) == {"busqueda", "modelo", "procesamiento", "validacion"}
    assert registro["tokens_entrada"] == 100
    assert registro["tokens_salida"] == 50
    assert registro["costo_usd"] == observabilidad.calcular_costo_tokens(100, 50)


def test_los_eventos_no_incluyen_la_pregunta(monkeypatch):
    modelo = GenericFakeChatModel(messages=iter([AIMessage(content=JSON_CON_CITA_INEXISTENTE)]))
    monkeypatch.setattr(
        logica, "obtener_componentes", lambda: (BuscadorFalso(), cadena.armar_cadena(modelo))
    )

    logica.generar_borrador(PREGUNTA)

    eventos = leer("eventos.jsonl")
    assert [e["evento"] for e in eventos] == ["citas_invalidas"]
    assert PREGUNTA not in json.dumps(eventos)