# config.py
# Configuracion del servicio: lee las variables de entorno y, fuera de Docker,
# tambien el archivo .env de la raiz del repositorio. En Docker no hay .env
# dentro de la imagen, por lo que las variables llegan desde compose.yml.

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Ruta absoluta: no depende del directorio desde el que se ejecute la API.
RUTA_ENV = Path(__file__).resolve().parent.parent / ".env"


class ConfiguracionIncompleta(Exception):
    # Falta una variable de entorno obligatoria.
    pass


@lru_cache(maxsize=1)
def cargar_entorno():
    # Singleton: el archivo se lee una sola vez. load_dotenv no pisa las
    # variables que ya existen, asi que el entorno real tiene prioridad.
    load_dotenv(RUTA_ENV)


def entorno():
    # Dato de configuracion: no es secreto y tiene valor por omision.
    cargar_entorno()
    return os.environ.get("ENTORNO", "desarrollo")


def modelo_configurado():
    cargar_entorno()
    return bool(os.environ.get("GEMINI_API_KEY"))


def clave_modelo():
    # Devuelve la clave solo cuando se necesita, nunca al importar.
    cargar_entorno()
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        raise ConfiguracionIncompleta(
            "Falta la variable de entorno GEMINI_API_KEY."
        )
    return clave