# errores.py
# Manejadores de error de la API. Todos responden con el mismo formato JSON
# (codigo, mensaje y, en validaciones, los campos con problema), con mensajes
# pensados para quien usa el servicio. Tambien arma los ejemplos de error que
# muestra /docs, a partir de los mismos mensajes que devuelven los manejadores.

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.cadena import RespuestaInvalida
from src.config import ConfiguracionIncompleta
from src.esquemas import CampoInvalido, ErrorRespuesta
from src.logica import ModeloNoDisponible
from src.seguridad import IntentoDeInyeccion

registro = logging.getLogger("api.errores")

CODIGOS = {404: "no_encontrado", 405: "metodo_no_permitido"}
MENSAJES = {
    400: "La descripción fue bloqueada por seguridad, o la solicitud no se pudo leer.",
    404: "Recurso no encontrado.",
    405: "Método no permitido para este recurso.",
    422: "La entrada no es válida.",
    500: "Error interno del servicio.",
    502: "El modelo no respondió o su respuesta no fue válida.",
    503: "El servicio no está configurado.",
}

# Mensajes que ve quien usa el servicio. Se definen una sola vez para que el
# manejador y el ejemplo de /docs digan siempre lo mismo
MENSAJE_BLOQUEADA = (
    "No pudimos procesar su descripción porque contiene instrucciones que no están permitidas. "
    "Descríbanos su negocio con sus propias palabras e inténtelo de nuevo."
)
MENSAJE_SOLICITUD_INVALIDA = (
    "No pudimos leer su solicitud. "
    "Verifique que el cuerpo sea un JSON válido codificado en UTF-8."
)
MENSAJE_RESPUESTA_INVALIDA = (
    "No logramos armar la propuesta esta vez. Por favor, inténtelo nuevamente."
)
MENSAJE_MODELO_NO_DISPONIBLE = (
    "El proveedor del modelo presenta problemas técnicos en este momento. "
    "Por favor, inténtelo nuevamente en unos minutos."
)
MENSAJE_SERVICIO_NO_CONFIGURADO = (
    "El servicio aún no está listo para generar propuestas. Por favor, contacte al administrador."
)


def ejemplo(resumen, codigo, mensaje, campos=None):
    valor = {"codigo": codigo, "mensaje": mensaje}
    if campos:
        valor["campos"] = campos
    return {"summary": resumen, "value": valor}


# Un ejemplo propio por cada codigo de error: asi /docs no repite el mismo
# ejemplo en todos los estados
EJEMPLOS = {
    400: {
        "entrada_bloqueada": ejemplo(
            "Entrada bloqueada", "entrada_bloqueada", MENSAJE_BLOQUEADA
        ),
        "solicitud_invalida": ejemplo(
            "Solicitud ilegible", "solicitud_invalida", MENSAJE_SOLICITUD_INVALIDA
        ),
    },
    405: {
        "metodo_no_permitido": ejemplo(
            "Método no permitido", CODIGOS[405], MENSAJES[405]
        ),
    },
    422: {
        "entrada_invalida": ejemplo(
            "Entrada inválida",
            "entrada_invalida",
            MENSAJES[422],
            [{"campo": "descripcion", "problema": "Field required"}],
        ),
    },
    500: {
        "error_interno": ejemplo("Error interno", "error_interno", MENSAJES[500]),
    },
    502: {
        "respuesta_invalida": ejemplo(
            "Respuesta del modelo inválida",
            "respuesta_invalida",
            MENSAJE_RESPUESTA_INVALIDA,
        ),
        "modelo_no_disponible": ejemplo(
            "Modelo no disponible",
            "modelo_no_disponible",
            MENSAJE_MODELO_NO_DISPONIBLE,
        ),
    },
    503: {
        "servicio_no_configurado": ejemplo(
            "Servicio no configurado",
            "servicio_no_configurado",
            MENSAJE_SERVICIO_NO_CONFIGURADO,
        ),
    },
}


def error(estado, codigo, mensaje, campos=None, headers=None):
    cuerpo = ErrorRespuesta(codigo=codigo, mensaje=mensaje, campos=campos)
    return JSONResponse(
        status_code=estado,
        content=cuerpo.model_dump(exclude_none=True),
        headers=headers,
    )


def respuestas(*estados):
    return {
        estado: {
            "model": ErrorRespuesta,
            "description": MENSAJES[estado],
            "content": {"application/json": {"examples": EJEMPLOS[estado]}},
        }
        for estado in estados
    }


def entrada_invalida(request: Request, exc: RequestValidationError):
    campos = [
        CampoInvalido(
            campo="cuerpo" if e["type"] == "json_invalid" else ".".join(str(p) for p in e["loc"][1:]),
            problema=e["msg"],
        )
        for e in exc.errors()
    ]
    return error(422, "entrada_invalida", MENSAJES[422], campos)


def entrada_bloqueada(request: Request, exc: IntentoDeInyeccion):
    # No se dice que patron se detecto, para no darle pistas a quien ataca
    return error(400, "entrada_bloqueada", MENSAJE_BLOQUEADA)


def respuesta_invalida(request: Request, exc: RespuestaInvalida):
    return error(502, "respuesta_invalida", MENSAJE_RESPUESTA_INVALIDA)


def modelo_no_disponible(request: Request, exc: ModeloNoDisponible):
    return error(502, "modelo_no_disponible", MENSAJE_MODELO_NO_DISPONIBLE)


def servicio_no_configurado(request: Request, exc: ConfiguracionIncompleta):
    return error(503, "servicio_no_configurado", MENSAJE_SERVICIO_NO_CONFIGURADO)


def error_http(request: Request, exc: StarletteHTTPException):
    # Un 400 del framework significa que el cuerpo no se pudo leer (por ejemplo,
    # texto que no esta en UTF-8). No es una inyeccion: esa tiene su propio manejador
    if exc.status_code == 400:
        return error(400, "solicitud_invalida", MENSAJE_SOLICITUD_INVALIDA, headers=exc.headers)
    codigo = CODIGOS.get(exc.status_code, "error_http")
    mensaje = MENSAJES.get(exc.status_code, str(exc.detail))
    return error(exc.status_code, codigo, mensaje, headers=exc.headers)


def error_interno(request: Request, exc: Exception):
    registro.error(
        "Error no controlado en %s %s: %s",
        request.method,
        request.url.path,
        type(exc).__name__,
    )
    return error(500, "error_interno", MENSAJES[500])


def registrar(app: FastAPI):
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(IntentoDeInyeccion, entrada_bloqueada)
    app.add_exception_handler(RespuestaInvalida, respuesta_invalida)
    app.add_exception_handler(ModeloNoDisponible, modelo_no_disponible)
    app.add_exception_handler(ConfiguracionIncompleta, servicio_no_configurado)
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(Exception, error_interno)