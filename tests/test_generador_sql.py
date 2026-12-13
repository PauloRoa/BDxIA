# test_generador_sql.py
# Pruebas del generador de script SQL: la forma del script y, sobre todo, que no
# deje pasar nombres ni tipos que no esten permitidos. No usa la base de datos.

import pytest

from src.esquemas import Borrador, Columna, ClaveForanea, Tabla
from src.generador_sql import ScriptNoGenerable, generar_script


def columna(nombre, tipo="INTEGER", pk=False, obligatorio=False):
    return Columna(nombre=nombre, tipo=tipo, clave_primaria=pk, obligatorio=obligatorio)


def tienda():
    clientes = Tabla(nombre="clientes", columnas=[columna("id", "SERIAL", pk=True), columna("nombre", "VARCHAR(255)", obligatorio=True)])
    pedidos = Tabla(
        nombre="pedidos",
        columnas=[columna("id", "SERIAL", pk=True), columna("cliente_id", obligatorio=True)],
        claves_foraneas=[ClaveForanea(columna="cliente_id", tabla_destino="clientes", columna_destino="id")],
    )
    return [pedidos, clientes]


def test_script_de_una_tienda():
    script = generar_script(tienda())
    assert "CREATE TABLE clientes (" in script
    assert "    nombre VARCHAR(255) NOT NULL," in script
    assert "    PRIMARY KEY (id)" in script
    assert "ALTER TABLE pedidos ADD FOREIGN KEY (cliente_id) REFERENCES clientes (id);" in script


def test_las_claves_foraneas_van_despues_de_todas_las_tablas():
    # pedidos se entrega antes que clientes, pero el script sigue siendo valido
    script = generar_script(tienda())
    assert script.index("ALTER TABLE") > script.rindex("CREATE TABLE")


def test_clave_primaria_compuesta():
    tabla = Tabla(nombre="inscripciones", columnas=[columna("estudiante_id", pk=True), columna("curso_id", pk=True)])
    assert "PRIMARY KEY (estudiante_id, curso_id)" in generar_script([tabla])


def test_sin_tablas_el_script_es_vacio():
    assert generar_script([]) == ""


def test_el_tipo_se_normaliza_a_mayusculas():
    tabla = Tabla(nombre="a", columnas=[columna("id", " varchar(120) ", pk=True)])
    assert "id VARCHAR(120)" in generar_script([tabla])


@pytest.mark.parametrize("nombre", ["clientes; DROP TABLE x", "Clientes", "mi tabla", "1tabla", "a" * 64, "a\n"])
def test_nombre_de_tabla_no_permitido(nombre):
    tabla = Tabla(nombre=nombre, columnas=[columna("id", pk=True)])
    with pytest.raises(ScriptNoGenerable) as error:
        generar_script([tabla])
    # El mensaje dice que regla fallo, pero no repite el texto del modelo
    assert "DROP" not in str(error.value)


def test_nombre_de_columna_no_permitido():
    tabla = Tabla(nombre="a", columnas=[columna("id); DROP TABLE a; --", pk=True)])
    with pytest.raises(ScriptNoGenerable):
        generar_script([tabla])


@pytest.mark.parametrize("tipo", ["TEXT); DROP TABLE a; --", "FOO", "VARCHAR(abc)", "INTEGER, x INTEGER"])
def test_tipo_no_permitido(tipo):
    tabla = Tabla(nombre="a", columnas=[columna("id", tipo, pk=True)])
    with pytest.raises(ScriptNoGenerable):
        generar_script([tabla])


def test_clave_foranea_con_nombre_no_permitido():
    tabla = Tabla(
        nombre="a",
        columnas=[columna("id", pk=True)],
        claves_foraneas=[ClaveForanea(columna="id", tabla_destino="b; DROP TABLE a", columna_destino="id")],
    )
    with pytest.raises(ScriptNoGenerable):
        generar_script([tabla])


def test_tabla_sin_clave_primaria():
    tabla = Tabla(nombre="a", columnas=[columna("dato", "TEXT")])
    with pytest.raises(ScriptNoGenerable):
        generar_script([tabla])


def test_el_borrador_tiene_valores_por_omision_para_el_script():
    borrador = Borrador(tablas=[])
    assert borrador.script_sql == ""
    assert borrador.validacion.estado == "no_ejecutada"