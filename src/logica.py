# logica.py
# Orquesta una consulta de punta a punta: valida la descripcion, busca contexto en
# el vector store, filtra inyecciones en los documentos, llama a la cadena, procesa
# la respuesta, valida el script SQL en PostgreSQL y registra tiempos, tokens y costo.
# Tambien responde el estado del servicio.

from functools import lru_cache

from src import cadena, config, rag_indexer
from src.esquemas import Borrador, Salud
from src.llm import obtener_embeddings, obtener_modelo_chat
from src.observabilidad import medir, registrar_consulta, registrar_evento
from src.seguridad import IntentoDeInyeccion, filtrar_documentos, verificar_descripcion
from src.validador_sql import validar_tablas


# Se lanza cuando falla la llamada al modelo o a los embeddings (red, cuota, tiempo agotado)
class ModeloNoDisponible(Exception):
    pass


# Patron Singleton: el buscador y la cadena se arman una sola vez y se reutilizan.
# El modelo y los embeddings tambien son singletons (src/llm.py). Asi la API puede
# arrancar y responder /salud sin clave, y solo falla al consultar si la clave falta
@lru_cache(maxsize=1)
def obtener_componentes():
    vectorstore = rag_indexer.cargar_vectorstore(obtener_embeddings())
    retriever = cadena.construir_retriever(vectorstore, rag_indexer.K_POR_DEFECTO)
    return retriever, cadena.armar_cadena(obtener_modelo_chat())


def generar_borrador(descripcion: str) -> Borrador:
    tiempos = {}

    # Capa 3 sobre la entrada del usuario: se rechaza antes de buscar o llamar al modelo
    try:
        verificar_descripcion(descripcion)
    except IntentoDeInyeccion:
        registrar_evento("inyeccion_bloqueada", origen="descripcion")
        raise

    retriever, cadena_rag = obtener_componentes()

    try:
        with medir(tiempos, "busqueda"):
            documentos = retriever.invoke(descripcion)
    except Exception as error:
        registrar_evento("busqueda_fallida", tipo=type(error).__name__)
        raise ModeloNoDisponible from None

    # Capa 3 sobre los documentos recuperados (inyeccion indirecta)
    limpios, descartados = filtrar_documentos(documentos)
    if descartados:
        registrar_evento("documentos_descartados", cantidad=len(descartados))
    if not limpios:
        return Borrador(tablas=[])

    contexto, citas = cadena.formatear_contexto(limpios)

    try:
        with medir(tiempos, "modelo"):
            mensaje = cadena_rag.invoke({"descripcion": descripcion, "contexto": contexto})
    except Exception as error:
        registrar_evento("modelo_fallido", tipo=type(error).__name__)
        raise ModeloNoDisponible from None

    try:
        with medir(tiempos, "procesamiento"):
            borrador, invalidas = cadena.procesar_respuesta(mensaje.text, citas)
    except cadena.RespuestaInvalida:
        registrar_evento("respuesta_invalida")
        raise
    if invalidas:
        registrar_evento("citas_invalidas", cantidad=invalidas)

    # El script se genera con codigo propio (no con el modelo) y se prueba en PostgreSQL
    with medir(tiempos, "validacion"):
        script, validacion = validar_tablas(borrador.tablas)
    borrador.script_sql = script
    borrador.validacion = validacion

    # Algunos modelos no informan tokens: en ese caso se registran como cero
    uso = mensaje.usage_metadata or {}
    registrar_consulta(
        descripcion,
        tiempos,
        uso.get("input_tokens", 0),
        uso.get("output_tokens", 0),
    )
    return borrador


def consultar_salud() -> Salud:
    modelo = "configurado" if config.modelo_configurado() else "sin clave"
    return Salud(estado="ok", entorno=config.entorno(), modelo=modelo)