# arranque.py
# Punto de entrada del contenedor. Indexa el corpus si hay clave del modelo y despues
# levanta la API. Si no hay clave o la indexacion falla, la API arranca igual, para
# que el contenedor no se caiga y /salud siga respondiendo.

import os

import uvicorn

from src import rag_indexer
from src.llm import obtener_embeddings


def indexar_si_hay_clave():
    if not os.getenv("GEMINI_API_KEY"):
        print("Aviso: no hay clave del modelo, se omite la indexacion del corpus.")
        return
    try:
        chunks = rag_indexer.dividir_documentos(rag_indexer.cargar_corpus())
        vectorstore = rag_indexer.indexar_corpus(chunks, obtener_embeddings())
        print(f"Indice listo: {vectorstore._collection.count()} chunks.")
    except Exception as error:
        # Solo el tipo de falla: el detalle podria incluir datos de la configuracion
        print("Aviso: no se pudo indexar el corpus:", type(error).__name__)


def main():
    indexar_si_hay_clave()
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()