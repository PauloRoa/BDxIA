# test_config.py
# Pruebas de la carga del archivo .env: la clave se lee desde el archivo cuando
# no esta en el entorno, y una variable del entorno tiene prioridad sobre el archivo.
# Usan solo claves falsas y un archivo temporal.

from src import config

# Referencia a la funcion real: el conftest la reemplaza en cada prueba para
# que un .env verdadero del equipo no interfiera con el resto de las pruebas.
CARGAR_REAL = config.cargar_entorno


def test_clave_se_lee_desde_el_archivo_env(tmp_path, monkeypatch):
    archivo = tmp_path / ".env"
    archivo.write_text("GEMINI_API_KEY=clave-falsa-123\n", encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_ENV", archivo)
    # setenv y luego delenv: asegura que la variable se restaure al terminar.
    monkeypatch.setenv("GEMINI_API_KEY", "valor-temporal")
    monkeypatch.delenv("GEMINI_API_KEY")

    # __wrapped__ salta la cache y vuelve a leer el archivo.
    CARGAR_REAL.__wrapped__()

    assert config.clave_modelo() == "clave-falsa-123"


def test_variable_del_entorno_tiene_prioridad(tmp_path, monkeypatch):
    archivo = tmp_path / ".env"
    archivo.write_text("GEMINI_API_KEY=clave-falsa-123\n", encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_ENV", archivo)
    monkeypatch.setenv("GEMINI_API_KEY", "clave-falsa-999")

    CARGAR_REAL.__wrapped__()

    assert config.clave_modelo() == "clave-falsa-999"