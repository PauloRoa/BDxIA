from pydantic import BaseModel, ConfigDict, Field


class SolicitudBorrador(BaseModel):
    """Descripción de un negocio para el que se quiere un borrador de base de datos."""

    model_config = ConfigDict(str_strip_whitespace=True)

    descripcion: str = Field(
        min_length=1,
        description="Descripción en lenguaje natural del negocio cuya base de datos se quiere diseñar. No puede estar vacía ni contener solo espacios.",
        examples=["Una tienda vende productos a clientes que hacen pedidos"],
    )


class Tabla(BaseModel):
    nombre: str = Field(
        description="Nombre de la tabla propuesta en el borrador.",
        examples=["clientes"],
    )


class Borrador(BaseModel):
    """Borrador de la base de datos propuesto para el negocio descrito."""

    tablas: list[Tabla] = Field(
        description="Tablas propuestas para el negocio descrito.",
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