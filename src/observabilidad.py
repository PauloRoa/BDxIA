# observabilidad.py
# Medicion y registro de cada consulta. Mide la latencia por etapa, calcula el costo
# estimado a partir de los tokens y escribe una linea JSON por consulta en
# logs/consultas.jsonl (R12). Los eventos operativos van aparte, sin la pregunta.

import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

RAIZ = Path(__file__).resolve().parent.parent

# La carpeta se puede cambiar por variable de entorno (por ejemplo, para montarla como volumen)
CARPETA_LOGS = Path(os.getenv("LOGS_DIR", RAIZ / "logs"))

# Precios en dolares por token (0.25 y 1.50 USD por millon de tokens de entrada y salida)
PRECIO_ENTRADA = 0.25 / 1_000_000
PRECIO_SALIDA = 1.50 / 1_000_000


@contextmanager
def medir(tiempos, etapa):
    # Guarda en el diccionario cuantos milisegundos tardo el bloque, incluso si falla
    inicio = perf_counter()
    try:
        yield
    finally:
        tiempos[etapa] = round((perf_counter() - inicio) * 1000, 1)


def calcular_costo_tokens(tokens_entrada, tokens_salida):
    # Costo estimado en dolares; es una estimacion con los precios de arriba
    return round(tokens_entrada * PRECIO_ENTRADA + tokens_salida * PRECIO_SALIDA, 6)


def _fecha():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _escribir_linea(nombre_archivo, registro):
    # Una linea JSON por registro; ensure_ascii=False conserva las tildes de la pregunta
    CARPETA_LOGS.mkdir(parents=True, exist_ok=True)
    with open(CARPETA_LOGS / nombre_archivo, "a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False) + "\n")


def registrar_consulta(pregunta, latencias_ms, tokens_entrada, tokens_salida):
    # Registro de R12: fecha, pregunta, latencia por etapa, tokens y costo estimado
    registro = {
        "fecha": _fecha(),
        "pregunta": pregunta,
        "latencia_ms": latencias_ms,
        "tokens_entrada": tokens_entrada,
        "tokens_salida": tokens_salida,
        "costo_usd": calcular_costo_tokens(tokens_entrada, tokens_salida),
    }
    _escribir_linea("consultas.jsonl", registro)
    return registro


def registrar_evento(evento, **campos):
    # Eventos operativos (bloqueos, citas invalidas, fallas). Nunca recibe la pregunta
    _escribir_linea("eventos.jsonl", {"fecha": _fecha(), "evento": evento, **campos})