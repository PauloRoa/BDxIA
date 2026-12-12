# logica.py
# Funcionalidad del servicio, sin nada de HTTP.
# Por ahora la generacion del borrador esta simulada; se reemplaza por
# la cadena real con recuperacion de contexto.

from src import config
from src.esquemas import Borrador, Salud, Tabla

# Mientras sea True, el borrador es fijo y no usa la descripcion
SIMULADA = True


def generar_borrador(descripcion: str) -> Borrador:
    # Devuelve un borrador fijo sin usar la descripcion del negocio.
    # Se reemplaza por la cadena real al conectar la logica de generacion.
    return Borrador(
        tablas=[
            Tabla(nombre="clientes"),
            Tabla(nombre="productos"),
            Tabla(nombre="pedidos"),
        ]
    )


def consultar_salud() -> Salud:
    # Informa si hay clave configurada, nunca la clave misma
    modelo = "configurado" if config.modelo_configurado() else "sin clave"
    return Salud(estado="ok", entorno=config.entorno(), modelo=modelo)