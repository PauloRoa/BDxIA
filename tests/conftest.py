# conftest.py
# Configuracion comun de las pruebas. Ninguna prueba usa la clave real ni escribe en
# las carpetas del proyecto: la clave es falsa y los logs van a una carpeta temporal.

import pytest

from src import observabilidad


@pytest.fixture(autouse=True)
def entorno_de_prueba(monkeypatch, tmp_path):
    # Clave falsa: las pruebas nunca llaman al modelo, solo necesitan que exista
    monkeypatch.setenv("GEMINI_API_KEY", "clave-falsa-123")
    # Los registros se escriben en una carpeta temporal y no en logs/
    monkeypatch.setattr(observabilidad, "CARPETA_LOGS", tmp_path / "logs")