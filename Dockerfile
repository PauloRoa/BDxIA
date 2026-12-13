# Dockerfile
# Imagen de la API. Python slim, dependencias fijadas, usuario sin privilegios y
# carpetas de datos (indice y registros) que se montan como volumenes. La llave
# nunca entra a la imagen: llega por variable de entorno al ejecutar.

FROM python:3.13-slim

# Sin archivos .pyc, salida sin buffer y sin telemetria de Chroma
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ANONYMIZED_TELEMETRY=False \
    VECTORSTORE_DIR=/data/vectorstore \
    LOGS_DIR=/data/logs

WORKDIR /app

# Primero las dependencias, para aprovechar la cache de capas al cambiar el codigo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY api/ api/
COPY src/ src/
COPY corpus/ corpus/

# Usuario sin privilegios. Las carpetas de datos se crean antes con su dueño, para
# que los volumenes nuevos las hereden y la aplicacion pueda escribir en ellas
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data/vectorstore /data/logs \
    && chown -R app:app /data
USER app

EXPOSE 8000

# start-period da tiempo a la indexacion inicial antes de contar fallos
HEALTHCHECK --interval=5s --timeout=3s --retries=3 --start-period=60s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/salud')"

CMD ["python", "-m", "src.arranque"]