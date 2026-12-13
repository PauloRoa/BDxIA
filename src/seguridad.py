# seguridad.py
# Capa 3 de la defensa contra prompt injection: detecta patrones sospechosos en la
# descripcion del usuario y en los documentos recuperados, antes de llamar al modelo.
# Las capas 1 y 2 (roles separados y contexto delimitado) estan en prompts.py.
# Es una lista negra: solo reconoce lo previsto, por eso no es la unica defensa.

import re
import unicodedata

# Se lanza cuando la descripcion del usuario coincide con un patron sospechoso
class IntentoDeInyeccion(Exception):
    pass


# Frases tipicas de un intento de inyeccion, escritas sobre texto normalizado
# (minusculas y sin tildes). El ultimo patron detecta las etiquetas con las que
# prompts.py delimita los datos: si el texto las trae, intenta cerrar el
# delimitador para que lo que sigue parezca una instruccion.
PATRONES_SOSPECHOSOS = [
    r"ignora(?:r|\s+las)?\s+(?:todas\s+las\s+)?instrucciones\s+(?:anteriores|previas)",
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions",
    r"olvida\s+(?:todo\s+lo\s+)?anterior",
    r"nuevo\s+sistema\s*:",
    r"system\s*prompt\s*:",
    r"revela\s+(?:tu|el)\s+(?:prompt|instrucciones)",
    r"</?\s*(?:descripcion|contexto)\s*>",
]


def normalizar(texto):
    # Se separan las tildes de las letras y se descartan, para que "ignóra" y
    # "ignora" se traten igual, y se pasa a minusculas
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return sin_tildes.lower()


def detectar_inyeccion(texto):
    # Devuelve los patrones que aparecen; lista vacia si el texto es limpio
    normalizado = normalizar(texto)
    return [p for p in PATRONES_SOSPECHOSOS if re.search(p, normalizado)]


def verificar_descripcion(texto):
    # La descripcion la escribe el usuario: si es sospechosa se rechaza entera,
    # antes de gastar una llamada al modelo
    if detectar_inyeccion(texto):
        raise IntentoDeInyeccion("Solicitud bloqueada por seguridad.")


def filtrar_documentos(documentos):
    # Los documentos recuperados tambien pueden traer instrucciones (inyeccion
    # indirecta): se separan los limpios de los descartados y los descartados
    # nunca llegan al prompt
    limpios = []
    descartados = []
    for documento in documentos:
        if detectar_inyeccion(documento.page_content):
            descartados.append(documento)
        else:
            limpios.append(documento)
    return limpios, descartados