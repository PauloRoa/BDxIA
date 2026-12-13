# esquemas.py
# Contratos de datos del servicio: lo que recibe la API, lo que devuelve y el
# formato del JSON que se le pide al modelo. Se validan con Pydantic.

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# Entrada de la API
class SolicitudBorrador(BaseModel):
    # Una descripcion de solo espacios equivale a vacia y se rechaza
    model_config = ConfigDict(str_strip_whitespace=True)

    descripcion: str = Field(
        min_length=1,
        description="Descripción en lenguaje natural del negocio cuya base de datos se quiere diseñar. No puede estar vacía ni contener solo espacios.",
        examples=["Una tienda vende productos a clientes que hacen pedidos"],
    )


# Piezas del diseño de la base de datos
class Columna(BaseModel):
    nombre: str = Field(
        min_length=1,
        description="Nombre de la columna.",
        examples=["cliente_id"],
    )
    tipo: str = Field(
        min_length=1,
        description="Tipo de dato de PostgreSQL.",
        examples=["INTEGER", "VARCHAR(120)"],
    )
    clave_primaria: bool = Field(
        default=False,
        description="Indica si la columna es la clave primaria de la tabla.",
    )
    obligatorio: bool = Field(
        default=False,
        description="Indica si la columna no admite valores nulos.",
    )


class ClaveForanea(BaseModel):
    columna: str = Field(
        min_length=1,
        description="Columna de esta tabla que referencia a otra.",
        examples=["cliente_id"],
    )
    tabla_destino: str = Field(
        min_length=1,
        description="Tabla a la que apunta la clave foránea.",
        examples=["clientes"],
    )
    columna_destino: str = Field(
        min_length=1,
        description="Columna de la tabla destino, normalmente su clave primaria.",
        examples=["id"],
    )


class Tabla(BaseModel):
    nombre: str = Field(
        min_length=1,
        description="Nombre de la tabla propuesta en el borrador.",
        examples=["clientes"],
    )
    columnas: list[Columna] = Field(
        description="Columnas de la tabla.",
    )
    claves_foraneas: list[ClaveForanea] = Field(
        default_factory=list,
        description="Claves foráneas de la tabla. Vacía si no referencia a otras.",
    )


# Formato del JSON que responde el modelo. Las fuentes llegan como los numeros
# del contexto ([1], [2]); el codigo los traduce despues a nombres de archivo.
# Los campos que sobren se ignoran, y los que falten o tengan otro tipo se rechazan.
class SalidaModelo(BaseModel):
    tablas: list[Tabla]
    fuentes: list[int] = Field(default_factory=list)


# Resultado de ejecutar el script SQL en PostgreSQL (siempre con rollback)
class Validacion(BaseModel):
    estado: Literal["valida", "invalida", "no_ejecutada"] = Field(
        default="no_ejecutada",
        description="valida: PostgreSQL aceptó el script. invalida: lo rechazó o no se pudo generar. no_ejecutada: no se probó, por ejemplo si la base no responde.",
        examples=["valida"],
    )
    detalle: str | None = Field(
        default=None,
        description="Motivo cuando el estado no es valida: el error de PostgreSQL o la razón por la que no se ejecutó.",
    )


# Salida de la API: el mismo diseno, con las fuentes ya como nombres de archivo
class Borrador(BaseModel):
    tablas: list[Tabla] = Field(
        description="Tablas propuestas para el negocio descrito.",
    )
    fuentes: list[str] = Field(
        default_factory=list,
        description="Documentos de buenas prácticas en que se apoya la propuesta.",
        examples=[["clave_primaria.md", "clave_foranea.md"]],
    )
    script_sql: str = Field(
        default="",
        description="Script SQL de PostgreSQL que crea las tablas propuestas. Vacío si no hay tablas o no se pudo generar.",
    )
    validacion: Validacion = Field(
        default_factory=Validacion,
        description="Resultado de probar el script en PostgreSQL.",
    )


class Salud(BaseModel):
    estado: str = Field(
        description="Estado del servicio.",
        examples=["ok"],
    )
    entorno: str = Field(
        description="Entorno de ejecución configurado: desarrollo o produccion.",
        examples=["desarrollo"],
    )
    modelo: str = Field(
        description="Indica si la clave del modelo está configurada, sin revelarla.",
        examples=["sin clave", "configurado"],
    )


# Formato comun de error de toda la API
class CampoInvalido(BaseModel):
    campo: str = Field(
        description="Nombre del campo con el problema.",
        examples=["descripcion"],
    )
    problema: str = Field(
        description="Motivo por el que el valor no es válido.",
        examples=["String should have at least 1 character"],
    )


class ErrorRespuesta(BaseModel):
    codigo: str = Field(
        description="Código estable del error, para que el cliente decida qué hacer.",
        examples=["entrada_invalida"],
    )
    mensaje: str = Field(
        description="Explicación breve del error.",
        examples=["La entrada no es válida."],
    )
    campos: list[CampoInvalido] | None = Field(
        default=None,
        description="Campos inválidos. Solo aparece en errores de validación.",
    )