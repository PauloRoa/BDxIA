# main.py
# Capa HTTP del servicio: define la aplicacion FastAPI y sus rutas.
# Cada endpoint solo delega en la logica, sin tomar decisiones de negocio.

from fastapi import FastAPI

from api import errores
from src import logica
from src.esquemas import Borrador, Salud, SolicitudBorrador

app = FastAPI(
    title="Generador de propuestas de diseño de base de datos",
    description="Recibe la descripción de un negocio y devuelve una propuesta de diseño de su base de datos relacional.",
    version="0.1.0",
)

# Se instalan los manejadores justo despues de crear la aplicacion
# para que todo error salga con el mismo formato JSON
errores.registrar(app)


@app.get(
    "/salud",
    response_model=Salud,
    summary="Consultar el estado del servicio",
    tags=["servicio"],
    responses=errores.respuestas(405, 500),
)
def salud():
    return logica.consultar_salud()


@app.post(
    "/propuestas",
    response_model=Borrador,
    summary="Generar la propuesta de diseño de una base de datos",
    tags=["propuestas"],
    responses=errores.respuestas(405, 422, 500),
)
def crear_propuesta(solicitud: SolicitudBorrador):
    # La validacion de la entrada ya ocurrio en el modelo de la solicitud
    return logica.generar_borrador(solicitud.descripcion)