# conftest.py
# Configuracion comun de las pruebas. Ninguna prueba usa la clave real ni escribe en
# las carpetas del proyecto: la clave es falsa y los logs van a una carpeta temporal.

import psycopg
import pytest

from src import config, observabilidad, validador_sql


@pytest.fixture(autouse=True)
def entorno_de_prueba(monkeypatch, tmp_path):
    # Clave falsa: las pruebas nunca llaman al modelo, solo necesitan que exista
    monkeypatch.setenv("GEMINI_API_KEY", "clave-falsa-123")
    # Un .env real del equipo no debe influir en las pruebas: se anula su lectura
    monkeypatch.setattr(config, "cargar_entorno", lambda: None)
    # Los registros se escriben en una carpeta temporal y no en logs/
    monkeypatch.setattr(observabilidad, "CARPETA_LOGS", tmp_path / "logs")


@pytest.fixture(autouse=True)
def sin_base_de_datos(monkeypatch):
    # Ninguna prueba se conecta a PostgreSQL: la conexion falla como si la base
    # estuviera caida, y las pruebas que necesitan una usan una conexion simulada
    def conexion_imposible():
        raise psycopg.OperationalError("sin base de datos en las pruebas")

    monkeypatch.setattr(validador_sql, "conectar", conexion_imposible)