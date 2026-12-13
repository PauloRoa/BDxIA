# test_rag_indexer.py
# Pruebas de R6: corpus propio de al menos 3 documentos, indexacion sin duplicar y
# busqueda de prueba que devuelve chunks con su fuente. Usa embeddings falsos y un
# indice temporal: no llama a la API ni toca vectorstore/.

import pytest
from langchain_core.embeddings.fake import DeterministicFakeEmbedding

from src import rag_indexer


@pytest.fixture
def embeddings():
    return DeterministicFakeEmbedding(size=32)


@pytest.fixture
def chunks():
    return rag_indexer.dividir_documentos(rag_indexer.cargar_corpus())


def test_corpus_tiene_al_menos_tres_documentos():
    documentos = rag_indexer.cargar_corpus()
    assert len(documentos) >= 3
    assert all(d.metadata["fuente"].endswith(".md") for d in documentos)


def test_chunks_respetan_el_tamano_y_conservan_la_fuente(chunks):
    assert all(len(c.page_content) <= rag_indexer.CHUNK_SIZE for c in chunks)
    assert all("fuente" in c.metadata for c in chunks)


def test_ids_son_estables_y_unicos(chunks):
    ids = rag_indexer.generar_ids(chunks)
    assert ids == rag_indexer.generar_ids(chunks)
    assert len(ids) == len(set(ids)) == len(chunks)


def test_indexar_dos_veces_no_duplica(tmp_path, embeddings, chunks):
    carpeta = tmp_path / "indice"
    primera = rag_indexer.indexar_corpus(chunks, embeddings, carpeta)
    cantidad = primera._collection.count()
    segunda = rag_indexer.indexar_corpus(chunks, embeddings, carpeta)
    assert cantidad == len(chunks)
    assert segunda._collection.count() == cantidad


def test_indexar_retira_chunks_que_ya_no_estan_en_el_corpus(tmp_path, embeddings, chunks):
    carpeta = tmp_path / "indice"
    rag_indexer.indexar_corpus(chunks, embeddings, carpeta)
    reducido = rag_indexer.indexar_corpus(chunks[:3], embeddings, carpeta)
    assert reducido._collection.count() == 3


def test_busqueda_devuelve_chunks_con_su_fuente(tmp_path, embeddings, chunks):
    vectorstore = rag_indexer.indexar_corpus(chunks, embeddings, tmp_path / "indice")
    resultados = rag_indexer.buscar(vectorstore, "clave foranea", k=3)
    fuentes_validas = {d.metadata["fuente"] for d in rag_indexer.cargar_corpus()}
    assert len(resultados) == 3
    assert all(r.metadata["fuente"] in fuentes_validas for r in resultados)