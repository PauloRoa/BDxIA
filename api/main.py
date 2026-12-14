# main.py
# Aplicacion FastAPI: expone /salud y POST /propuestas, y delega el trabajo en
# src/logica.py. La documentacion interactiva queda en /docs.

from fastapi import FastAPI

from api import errores
from api.ejemplos import EJEMPLO_PROPUESTA, EJEMPLO_SALUD
from src import logica
from src.esquemas import Borrador, Salud, SolicitudBorrador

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