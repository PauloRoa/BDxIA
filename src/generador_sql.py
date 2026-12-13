# generador_sql.py
# Convierte las tablas propuestas por el modelo en un script SQL de PostgreSQL.
# Es una funcion pura (no usa la red ni la base) y es la barrera de seguridad entre
# la salida del modelo y la base de datos: los nombres y los tipos se validan antes
# de armar el texto, y solo se generan sentencias CREATE TABLE y ALTER TABLE.

import re

# Nombres en minuscula, con letras, digitos y guion bajo, como los acepta PostgreSQL
# sin comillas. fullmatch exige que coincida el texto completo, sin saltos de linea
NOMBRE_VALIDO = re.compile(r"[a-z_][a-z0-9_]{0,62}")

# Lista de tipos permitidos. Cualquier otro texto se rechaza, porque el tipo es la
# parte del script con mas libertad para colar sentencias ajenas
TIPO_VALIDO = re.compile(
    r"SERIAL|BIGSERIAL|SMALLINT|INTEGER|INT|BIGINT|REAL|DOUBLE PRECISION|BOOLEAN"
    r"|TEXT|DATE|TIME|TIMESTAMP|TIMESTAMPTZ|UUID|JSONB"
    r"|(?:VARCHAR|CHAR)\(\d{1,4}\)"
    r"|(?:NUMERIC|DECIMAL)\(\d{1,2}(?:,\d{1,2})?\)"
)


# Se lanza cuando las tablas no se pueden convertir en un script seguro. El mensaje
# no repite el texto del modelo: solo dice que regla no se cumplio
class ScriptNoGenerable(Exception):
    pass


def validar_nombre(nombre, tipo_de_nombre):
    if not NOMBRE_VALIDO.fullmatch(nombre):
        raise ScriptNoGenerable(
            f"Un nombre de {tipo_de_nombre} no es válido para PostgreSQL "
            "(minúsculas, números y guion bajo, hasta 63 caracteres)."
        )


def normalizar_tipo(tipo):
    normalizado = tipo.strip().upper()
    if not TIPO_VALIDO.fullmatch(normalizado):
        raise ScriptNoGenerable("Un tipo de dato no está entre los permitidos.")
    return normalizado


def crear_tabla(tabla):
    validar_nombre(tabla.nombre, "tabla")
    lineas = []
    claves = []
    for columna in tabla.columnas:
        validar_nombre(columna.nombre, "columna")
        linea = f"    {columna.nombre} {normalizar_tipo(columna.tipo)}"
        # Una clave primaria ya es NOT NULL, no hace falta repetirlo
        if columna.obligatorio and not columna.clave_primaria:
            linea += " NOT NULL"
        lineas.append(linea)
        if columna.clave_primaria:
            claves.append(columna.nombre)
    if not claves:
        raise ScriptNoGenerable("Una tabla no tiene clave primaria.")
    # Una sola restriccion permite claves primarias simples y compuestas
    lineas.append(f"    PRIMARY KEY ({', '.join(claves)})")
    return f"CREATE TABLE {tabla.nombre} (\n" + ",\n".join(lineas) + "\n);"


def agregar_claves_foraneas(tabla):
    sentencias = []
    for clave in tabla.claves_foraneas:
        validar_nombre(clave.columna, "columna")
        validar_nombre(clave.tabla_destino, "tabla")
        validar_nombre(clave.columna_destino, "columna")
        sentencias.append(
            f"ALTER TABLE {tabla.nombre} ADD FOREIGN KEY ({clave.columna}) "
            f"REFERENCES {clave.tabla_destino} ({clave.columna_destino});"
        )
    return sentencias


def generar_script(tablas):
    # Primero todas las tablas y despues las claves foraneas: asi el orden en que el
    # modelo entrego las tablas no importa, ni siquiera si se referencian entre si
    if not tablas:
        return ""
    sentencias = [crear_tabla(tabla) for tabla in tablas]
    for tabla in tablas:
        sentencias.extend(agregar_claves_foraneas(tabla))
    return "\n\n".join(sentencias) + "\n"