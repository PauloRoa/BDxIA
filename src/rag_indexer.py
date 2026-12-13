# rag_indexer.py
# Indexacion y busqueda del corpus de buenas practicas: divide los documentos en
# chunks, calcula sus embeddings y los guarda en Chroma sin duplicar al repetir
# la indexacion. Se ejecuta con: python -m src.rag_indexer

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src import config

RAIZ = Path(__file__).resolve().parents[1]
CARPETA_CORPUS = RAIZ / "corpus"
# La carpeta del indice se puede cambiar por variable de entorno: en Docker vive
# en un volumen, fuera de la imagen. No es un secreto, por eso se lee al importar.
CARPETA_VECTORSTORE = Path(os.getenv("VECTORSTORE_DIR", RAIZ / "vectorstore"))
MODELO_EMBEDDINGS = "models/gemini-embedding-001"

# Los documentos tienen parrafos cortos: el splitter recursivo corta primero entre
# parrafos y con 500 caracteres cada documento queda en pocos chunks. El traslape
# es el 15 por ciento del tamano para no perder el sentido en los cortes.
CHUNK_SIZE = 500
CHUNK_OVERLAP = 75

# Cantidad de chunks que se recuperan por consulta: mas no siempre es mejor,
# porque los chunks poco relevantes diluyen la atencion del modelo
K_POR_DEFECTO = 3

PREGUNTA_DE_PRUEBA = "¿Para qué sirve una clave foránea?"


def cargar_corpus(carpeta=CARPETA_CORPUS):
    # La fuente de cada documento es el nombre de su archivo: es lo que se cita
    documentos = [
        Document(
            page_content=ruta.read_text(encoding="utf-8"),
            metadata={"fuente": ruta.name},
        )
        for ruta in sorted(carpeta.glob("*.md"))
    ]
    if not documentos:
        raise ValueError(f"No hay documentos .md en {carpeta}.")
    return documentos


def dividir_documentos(documentos, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    # Cada chunk conserva la fuente de su documento
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )
    return splitter.split_documents(documentos)


def construir_embeddings():
    # La clave se pide al usarla, no al importar, para que el servicio arranque sin ella
    return GoogleGenerativeAIEmbeddings(
        model=MODELO_EMBEDDINGS, google_api_key=config.clave_modelo()
    )


def generar_ids(chunks):
    # Un id estable por chunk: la fuente y su numero dentro del documento.
    # Con ids estables, guardar de nuevo actualiza el chunk en vez de duplicarlo
    contadores = {}
    ids = []
    for chunk in chunks:
        fuente = chunk.metadata["fuente"]
        numero = contadores.get(fuente, 0)
        ids.append(f"{fuente}_{numero}")
        contadores[fuente] = numero + 1
    return ids


def indexar_corpus(chunks, embeddings, carpeta=CARPETA_VECTORSTORE):
    # Deja el indice igual al corpus: actualiza los chunks existentes y borra los
    # ids que ya no corresponden a ningun chunk (por ejemplo, un documento retirado)
    ids = generar_ids(chunks)
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=str(carpeta),
        ids=ids,
    )
    sobrantes = [i for i in vectorstore.get()["ids"] if i not in ids]
    if sobrantes:
        vectorstore.delete(ids=sobrantes)
    return vectorstore


def cargar_vectorstore(embeddings, carpeta=CARPETA_VECTORSTORE):
    # Se reconecta al indice guardado sin calcular ningun embedding
    return Chroma(persist_directory=str(carpeta), embedding_function=embeddings)


def buscar(vectorstore, consulta, k=K_POR_DEFECTO):
    # Devuelve los k chunks mas parecidos a la consulta
    return vectorstore.similarity_search(consulta, k=k)


def main():
    load_dotenv()
    try:
        chunks = dividir_documentos(cargar_corpus())
        embeddings = construir_embeddings()
        vectorstore = indexar_corpus(chunks, embeddings)
    except Exception as error:
        # Sin traceback largo: se informa el tipo de falla y el detalle
        print("No se pudo indexar el corpus:", type(error).__name__)
        print("Detalle:", error)
        raise SystemExit(1)

    print(f"Chunks en el indice: {vectorstore._collection.count()}")
    # Busqueda de prueba: muestra los chunks recuperados y su fuente
    consulta = " ".join(sys.argv[1:]) or PREGUNTA_DE_PRUEBA
    print("Consulta de prueba:", consulta)
    for posicion, chunk in enumerate(buscar(vectorstore, consulta), start=1):
        print(f"[{posicion}] {chunk.metadata['fuente']}: {chunk.page_content[:120]}...")


if __name__ == "__main__":
    main()