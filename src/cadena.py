# cadena.py
# Piezas de la cadena RAG: el retriever sobre Chroma, el contexto
# numerado para citar y el paso de la respuesta del modelo (texto) a un borrador
# validado. La cadena de LangChain une el prompt con el modelo mediante |.
# El modelo se obtiene de src/llm.py (singleton).

import re

from pydantic import ValidationError

from src.esquemas import Borrador, SalidaModelo
from src.prompts import PROMPT


# Se lanza cuando el texto del modelo no es un JSON valido segun el contrato
class RespuestaInvalida(Exception):
    pass


def construir_retriever(vectorstore, k):
    # El retriever envuelve la busqueda por similitud con la interfaz invoke
    return vectorstore.as_retriever(search_kwargs={"k": k})


def formatear_contexto(documentos):
    # Numera los fragmentos desde 1, que es como los lee una persona, y guarda
    # en un diccionario a que archivo corresponde cada numero para citar despues
    lineas = []
    citas = {}
    for numero, documento in enumerate(documentos, start=1):
        lineas.append(f"[{numero}] {documento.page_content}")
        citas[numero] = documento.metadata.get("fuente", "desconocida")
    return "\n\n".join(lineas), citas


def armar_cadena(modelo):
    # Cadena LCEL: el prompt (roles system y human) alimenta al modelo de chat.
    # Devuelve el mensaje completo, no solo el texto, para poder leer los tokens
    return PROMPT | modelo


def extraer_json(texto):
    # Aunque el prompt pide solo JSON, el modelo a veces lo envuelve en un bloque
    # de codigo: se quitan esas lineas antes de interpretar el texto
    limpio = texto.strip()
    limpio = re.sub(r"^```(?:json)?\s*", "", limpio)
    limpio = re.sub(r"\s*```$", "", limpio)
    return limpio


def procesar_respuesta(texto, citas):
    # Pasa el texto del modelo a un Borrador. Devuelve el borrador y la cantidad
    # de citas que no existian en el contexto, para registrarlas
    try:
        salida = SalidaModelo.model_validate_json(extraer_json(texto))
    except ValidationError:
        # No se incluye el texto del modelo en el mensaje: solo el tipo de falla
        raise RespuestaInvalida("El modelo no respondió con el formato esperado.") from None
    validas = sorted({n for n in salida.fuentes if n in citas})
    invalidas = len(set(salida.fuentes)) - len(validas)
    fuentes = sorted({citas[n] for n in validas})
    return Borrador(tablas=salida.tablas, fuentes=fuentes), invalidas