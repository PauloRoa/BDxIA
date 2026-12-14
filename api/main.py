# main.py
# Aplicacion FastAPI: expone /salud y POST /propuestas, y delega el trabajo en
# src/logica.py. Ademas sirve la interfaz web en la ruta raiz, con sus archivos
# estaticos en /static. La documentacion interactiva queda en /docs.

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api import errores
from api.ejemplos import EJEMPLO_PROPUESTA, EJEMPLO_SALUD
from src import logica
from src.esquemas import Borrador, Salud, SolicitudBorrador

# Carpeta de la interfaz, calculada desde este archivo para que funcione igual
# en local, en pytest y dentro del contenedor
CARPETA_ESTATICA = Path(__file__).resolve().parent / "static"

# Solo se permiten recursos del mismo origen: bloquea scripts y estilos en linea
# y cualquier recurso externo, aunque el contenido mostrado venga de un modelo
POLITICA_SEGURIDAD = "default-src 'self'"

app = FastAPI(
    title="Generador de propuestas de diseño de base de datos",
    description="Recibe la descripción de un negocio y devuelve una propuesta de diseño de su base de datos relacional.",
    version="0.1.0",
)

errores.registrar(app)


@app.get(
    "/salud",
    response_model=Salud,
    summary="Consultar el estado del servicio",
    tags=["servicio"],
    responses={
        200: {
            "description": "Estado actual del servicio.",
            "content": {"application/json": {"example": EJEMPLO_SALUD}},
        },
        **errores.respuestas(405, 500),
    },
)
def salud():
    return logica.consultar_salud()


@app.post(
    "/propuestas",
    response_model=Borrador,
    summary="Generar la propuesta de diseño de una base de datos",
    tags=["propuestas"],
    responses={
        200: {
            "description": "Propuesta generada para el negocio descrito.",
            "content": {"application/json": {"example": EJEMPLO_PROPUESTA}},
        },
        **errores.respuestas(400, 405, 422, 500, 502, 503),
    },
)
def crear_propuesta(solicitud: SolicitudBorrador):
    return logica.generar_borrador(solicitud.descripcion)


# include_in_schema=False: la pagina no es parte del contrato de la API y no
# debe aparecer en /docs
@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(
        CARPETA_ESTATICA / "index.html",
        headers={"Content-Security-Policy": POLITICA_SEGURIDAD},
    )


# Si la carpeta no existe, Starlette falla al arrancar: es preferible a descubrir
# la pagina rota cuando alguien la abre
app.mount("/static", StaticFiles(directory=CARPETA_ESTATICA), name="static")