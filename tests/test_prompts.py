# test_prompts.py
# Pruebas de R4: la llamada al modelo usa una plantilla con roles system y human
# separados, y la respuesta del modelo se procesa como texto. No llama al LLM:
# se usa un modelo simulado.

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from src import cadena
from src.prompts import PROMPT

DESCRIPCION = "Una tienda vende productos a clientes"
CONTEXTO = "[1] Una clave foranea apunta a la clave primaria de otra tabla."
CITAS = {1: "clave_foranea.md", 2: "clave_primaria.md"}

JSON_VALIDO = (
    '{"tablas": [{"nombre": "clientes", "columnas": '
    '[{"nombre": "id", "tipo": "SERIAL", "clave_primaria": true, "obligatorio": true}]}], '
    '"fuentes": [1, 2]}'
)


def mensajes():
    return PROMPT.invoke({"descripcion": DESCRIPCION, "contexto": CONTEXTO}).to_messages()


def test_plantilla_separa_roles_system_y_human():
    assert [m.type for m in mensajes()] == ["system", "human"]


def test_datos_del_usuario_solo_van_en_el_rol_human():
    sistema, humano = mensajes()
    assert DESCRIPCION not in sistema.content
    assert CONTEXTO not in sistema.content
    assert DESCRIPCION in humano.content
    assert CONTEXTO in humano.content


def test_datos_van_delimitados_con_etiquetas():
    humano = mensajes()[1].content
    assert f"<descripcion>\n{DESCRIPCION}\n</descripcion>" in humano
    assert f"<contexto>\n{CONTEXTO}\n</contexto>" in humano


def test_cadena_devuelve_texto_del_modelo():
    modelo = GenericFakeChatModel(messages=iter([AIMessage(content=JSON_VALIDO)]))
    mensaje = cadena.armar_cadena(modelo).invoke({"descripcion": DESCRIPCION, "contexto": CONTEXTO})
    assert isinstance(mensaje.text, str)
    assert mensaje.text == JSON_VALIDO


def test_respuesta_valida_se_convierte_en_borrador_con_nombres_de_archivo():
    borrador, invalidas = cadena.procesar_respuesta(JSON_VALIDO, CITAS)
    assert [t.nombre for t in borrador.tablas] == ["clientes"]
    assert borrador.fuentes == ["clave_foranea.md", "clave_primaria.md"]
    assert invalidas == 0


def test_respuesta_dentro_de_bloque_de_codigo_tambien_se_procesa():
    texto = f"```json\n{JSON_VALIDO}\n```"
    borrador, _ = cadena.procesar_respuesta(texto, CITAS)
    assert borrador.tablas[0].nombre == "clientes"


def test_cita_inexistente_se_descarta_y_se_cuenta():
    texto = JSON_VALIDO.replace('"fuentes": [1, 2]', '"fuentes": [1, 9]')
    borrador, invalidas = cadena.procesar_respuesta(texto, CITAS)
    assert borrador.fuentes == ["clave_foranea.md"]
    assert invalidas == 1


@pytest.mark.parametrize("texto", ["esto no es json", '{"fuentes": [1]}', ""])
def test_respuesta_invalida_lanza_error_sin_exponer_el_texto(texto):
    with pytest.raises(cadena.RespuestaInvalida) as error:
        cadena.procesar_respuesta(texto, CITAS)
    assert "esto no es json" not in str(error.value)