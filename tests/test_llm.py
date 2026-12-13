# test_llm.py
# Pruebas del patron Singleton: el modelo de chat y el de embeddings se crean una
# sola vez y se reutilizan. Crear los objetos no llama a la API, por eso basta una clave falsa.

import pytest

from src import config, llm


@pytest.fixture(autouse=True)
def cache_limpia():
    # Cada prueba parte sin instancias guardadas
    llm.obtener_modelo_chat.cache_clear()
    llm.obtener_embeddings.cache_clear()
    yield
    llm.obtener_modelo_chat.cache_clear()
    llm.obtener_embeddings.cache_clear()


def test_modelo_de_chat_es_siempre_la_misma_instancia():
    assert llm.obtener_modelo_chat() is llm.obtener_modelo_chat()


def test_embeddings_son_siempre_la_misma_instancia():
    assert llm.obtener_embeddings() is llm.obtener_embeddings()


def test_sin_clave_falla_al_crear_y_no_guarda_el_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(config.ConfiguracionIncompleta):
        llm.obtener_modelo_chat()
    # Al configurar la clave, la siguiente llamada si crea la instancia
    monkeypatch.setenv("GEMINI_API_KEY", "clave-falsa-123")
    assert llm.obtener_modelo_chat() is not None