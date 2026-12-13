# validador_sql.py
# Prueba el script SQL en una base PostgreSQL real: lo ejecuta y siempre deshace
# los cambios (rollback), asi la base queda vacia y solo sirve para validar.
# Si la base no responde, la validacion queda como no_ejecutada y la API sigue
# funcionando. Solo ejecuta el script que arma generador_sql.py.

import os

import psycopg

from src.esquemas import Validacion
from src.generador_sql import ScriptNoGenerable, generar_script

# Tiempos maximos: sin ellos, una base caida o un script lento dejarian la API esperando
SEGUNDOS_CONEXION = 3
MILISEGUNDOS_SENTENCIA = 5000


def conectar():
    # Los datos de conexion vienen de variables de entorno; la contrasena solo del .env
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "validacion"),
        user=os.getenv("POSTGRES_USER", "bdxia"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=SEGUNDOS_CONEXION,
        options=f"-c statement_timeout={MILISEGUNDOS_SENTENCIA}",
    )


def mensaje_de(error):
    # El mensaje principal de PostgreSQL, sin el detalle ni la sentencia completa
    return error.diag.message_primary or str(error)


def validar_script(script, abrir_conexion=None):
    # La conexion se busca al llamar (no al definir) para poder reemplazarla en las pruebas
    abrir_conexion = abrir_conexion or conectar
    if not script:
        return Validacion(estado="no_ejecutada", detalle="No hay tablas que validar.")
    try:
        conexion = abrir_conexion()
    except psycopg.Error:
        return Validacion(estado="no_ejecutada", detalle="No fue posible conectar con PostgreSQL.")
    try:
        conexion.execute(script)
        return Validacion(estado="valida")
    except psycopg.errors.QueryCanceled:
        # El script se demoro mas del tiempo permitido: no es un veredicto sobre el diseno
        return Validacion(estado="no_ejecutada", detalle="PostgreSQL tardó demasiado en responder.")
    except psycopg.Error as error:
        return Validacion(estado="invalida", detalle=mensaje_de(error))
    finally:
        # Nunca se guarda nada: la base solo valida
        conexion.rollback()
        conexion.close()


def validar_tablas(tablas, abrir_conexion=None):
    # Devuelve el script y su validacion. Si las tablas no se pueden convertir en un
    # script seguro, no se llega a la base y se informa el motivo
    try:
        script = generar_script(tablas)
    except ScriptNoGenerable as error:
        return "", Validacion(estado="invalida", detalle=str(error))
    return script, validar_script(script, abrir_conexion)