# Dockerfile
# Receta de la imagen del servicio: Python con version fija, solo las
# librerias de ejecucion y el codigo de api y src. No contiene claves.

FROM python:3.13-slim

# Sin archivos de bytecode y con registros sin buffer, para ver los logs al instante
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Primero las dependencias: es lo que menos cambia, asi la capa de pip
# se reutiliza al editar el codigo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY api/ api/
COPY src/ src/

# Usuario sin privilegios: si alguien vulnera el servicio no es administrador
RUN useradd --create-home --uid 10001 app
USER app

# Documenta el puerto, pero no lo publica; eso lo hace compose
EXPOSE 8000

# Comprueba con Python porque la imagen slim no trae curl
HEALTHCHECK --interval=5s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request as u; \
  u.urlopen('http://127.0.0.1:8000/salud')"

# Escucha en 0.0.0.0 para ser alcanzable desde fuera del contenedor
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]