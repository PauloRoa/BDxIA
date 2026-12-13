# llm.py
# Patron Singleton: garantiza que el modelo de chat y el modelo de embeddings se
# creen una sola vez por aplicacion y se reutilicen en todas las consultas.
# lru_cache(maxsize=1) guarda la primera instancia y la devuelve en cada llamada.
# La clave se pide al crear la instancia, no al importar, para que la API arranque
# y responda /salud aunque falte; si falta, la excepcion no se guarda en cache.

from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from src import config

MODELO_CHAT = "gemini-3.1-flash-lite"
MODELO_EMBEDDINGS = "models/gemini-embedding-001"


@lru_cache(maxsize=1)
def obtener_modelo_chat():
    # Temperatura 0 para que la misma descripcion dé resultados lo mas parecidos
    # posible, y un tiempo maximo para no dejar la API esperando indefinidamente
    return ChatGoogleGenerativeAI(
        model=MODELO_CHAT,
        google_api_key=config.clave_modelo(),
        temperature=0,
        timeout=60,
    )


@lru_cache(maxsize=1)
def obtener_embeddings():
    return GoogleGenerativeAIEmbeddings(
        model=MODELO_EMBEDDINGS, google_api_key=config.clave_modelo()
    )