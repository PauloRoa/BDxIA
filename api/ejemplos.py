# ejemplos.py
# Ejemplos de las respuestas exitosas que muestra /docs. El script SQL es el que
# produce el generador con esas mismas tablas (una prueba lo verifica), para que
# la documentacion sea coherente con lo que la API responde de verdad.

EJEMPLO_SALUD = {
    "estado": "ok",
    "entorno": "desarrollo",
    "modelo": "configurado",
}

EJEMPLO_PROPUESTA = {
    "tablas": [
        {
            "nombre": "clientes",
            "columnas": [
                {"nombre": "id", "tipo": "INTEGER", "clave_primaria": True, "obligatorio": True},
                {"nombre": "nombre", "tipo": "VARCHAR(120)", "clave_primaria": False, "obligatorio": True},
            ],
            "claves_foraneas": [],
        },
        {
            "nombre": "pedidos",
            "columnas": [
                {"nombre": "id", "tipo": "INTEGER", "clave_primaria": True, "obligatorio": True},
                {"nombre": "cliente_id", "tipo": "INTEGER", "clave_primaria": False, "obligatorio": True},
                {"nombre": "fecha", "tipo": "DATE", "clave_primaria": False, "obligatorio": True},
            ],
            "claves_foraneas": [
                {"columna": "cliente_id", "tabla_destino": "clientes", "columna_destino": "id"},
            ],
        },
    ],
    "fuentes": ["clave_primaria.md", "clave_foranea.md"],
    "script_sql": 'CREATE TABLE clientes (\n    id INTEGER,\n    nombre VARCHAR(120) NOT NULL,\n    PRIMARY KEY (id)\n);\n\nCREATE TABLE pedidos (\n    id INTEGER,\n    cliente_id INTEGER NOT NULL,\n    fecha DATE NOT NULL,\n    PRIMARY KEY (id)\n);\n\nALTER TABLE pedidos ADD FOREIGN KEY (cliente_id) REFERENCES clientes (id);\n',
    # FastAPI omite los valores null en los ejemplos de /docs, por eso no aparece detalle
    "validacion": {"estado": "valida"},
}