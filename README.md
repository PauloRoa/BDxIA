# BDxIA: propuestas de diseño de bases de datos con IA generativa

Servicio web que recibe la descripción de un negocio en lenguaje natural y devuelve una **propuesta de diseño de base de datos relacional** para PostgreSQL: tablas, columnas, claves primarias y foráneas, el script SQL que las crea y el resultado de probar ese script en una base PostgreSQL real. Incluye una interfaz web para usarlo desde el navegador y una API documentada.

La propuesta se apoya en un corpus propio de buenas prácticas de diseño (RAG) y cita los documentos que usó. Es un **borrador para revisión humana**: no modifica bases existentes ni reemplaza el criterio de quien diseña.

Proyecto del Gate 3 de la especialización en Desarrollo con IA Generativa (Skillnest).

## Arquitectura

![Arquitectura del proyecto](docs/diagrama_arquitectura.png)

- **Servicio FastAPI:** sirve la interfaz web en `/`, recibe la descripción, valida la entrada y devuelve la propuesta.
- **Orquestación con LangChain:** busca contexto en Chroma, arma el prompt (roles `system` y `human` separados) y llama a Gemini.
- **Chroma:** base vectorial con el corpus de buenas prácticas (`corpus/`), guardada en un volumen.
- **Gemini:** genera la propuesta como JSON, que se valida con Pydantic.
- **PostgreSQL:** ejecuta el script SQL generado y lo deshace siempre; solo sirve para validar.

El flujo paso a paso de una consulta está en [`docs/flujo_consulta.png`](docs/flujo_consulta.png).

## Decisiones principales

- **Técnicas de LangChain:** cadena (LCEL) y RAG. Se descartaron los agentes: el flujo es fijo y no hay una decisión que delegar.
- **Modelo:** `gemini-3.1-flash-lite` para generar y `models/gemini-embedding-001` para los embeddings. En la comparación del Gate 1, el costo promedio por petición fue de US$ 0,000124, frente a US$ 0,000278 de `gemini-3.5-flash-lite`, con la misma calidad (4,5 de 5).
- **Chunking:** `chunk_size` de 500 caracteres y `chunk_overlap` de 75 (14 chunks en total).
- **Recuperación:** `k` = 4. En la evaluación con `k` de 1 a 5, es el menor valor con recall perfecto (1,0, frente a 0,95 con `k` = 3), a cambio de menor precisión (0,273).
- **Herramientas:** FastAPI y Pydantic (API y validación), LangChain, Chroma (vectores), PostgreSQL con `psycopg` (validación del SQL), Docker Compose y pytest.

El detalle, las alternativas descartadas y las limitaciones de cada decisión están en [`docs/decisiones.md`](docs/decisiones.md).

## Requisitos

- Git.
- Docker y Docker Compose (para la ejecución recomendada).
- Python 3.13 (solo para ejecutar sin Docker o correr las pruebas).
- Una clave de la API de Gemini, que se crea en [Google AI Studio](https://aistudio.google.com/apikey).
- Una terminal tipo bash: los comandos de este documento están escritos para Git Bash en Windows, o para la terminal de macOS o Linux.
- Opcional: PostgreSQL 17 con pgAdmin en su equipo, solo si quiere cargar el `.sql` descargado (vea [Interfaz web](#interfaz-web)). Para usar BDxIA no se necesita.

## Instalación y ejecución con Docker (recomendada)

1. Clone el repositorio:

```bash
git clone https://github.com/PauloRoa/BDxIA.git
cd BDxIA
```

2. Cree su archivo de configuración a partir de la plantilla (`-n` evita sobrescribir un `.env` que ya exista):

```bash
cp -n .env.example .env
```

3. Edite `.env` y complete `GEMINI_API_KEY` y `POSTGRES_PASSWORD`. La contraseña de PostgreSQL puede inventarla: solo se usa dentro de Docker. Use solo letras y números (un `$` lo interpreta Docker Compose como una variable).

4. Levante los servicios:

```bash
docker compose up -d --build --wait
```

La primera vez demora varios minutos porque construye la imagen. Al arrancar, el servicio indexa el corpus automáticamente si hay clave; si falta o la indexación falla, la API arranca igual y `/salud` responde.

5. Detenga los servicios cuando termine (el índice y los registros se conservan en volúmenes):

```bash
docker compose down
```

## Uso

La documentación interactiva de la API está en http://127.0.0.1:8000/docs.

**Consultar el estado del servicio:**

```bash
curl http://127.0.0.1:8000/salud
```

**Pedir una propuesta de diseño:**

```bash
curl -X POST http://127.0.0.1:8000/propuestas -H "Content-Type: application/json" -d '{"descripcion": "Una universidad tiene estudiantes que se inscriben en varios cursos"}'
```

La respuesta incluye las tablas propuestas, las fuentes del corpus en que se apoya, el `script_sql` y la `validacion` hecha en PostgreSQL:

```json
{
  "tablas": ["..."],
  "fuentes": ["relacion_muchos_a_muchos.md"],
  "script_sql": "CREATE TABLE estudiantes (...);",
  "validacion": {"estado": "valida", "detalle": null}
}
```

El `estado` de la validación puede ser `valida` (PostgreSQL aceptó el script), `invalida` (lo rechazó, con el motivo en `detalle`) o `no_ejecutada` (no se pudo probar, por ejemplo si la base no responde; la propuesta se entrega igual).

**Nota para Git Bash en Windows:** `curl` puede enviar las tildes con una codificación que no es UTF-8, y la API responde 400 `solicitud_invalida`. Escriba la tilde como `\u00e9` dentro del JSON, o use la documentación interactiva en `/docs` o la interfaz web.

### Errores

Todos los errores usan el mismo formato JSON, con un `codigo` estable y un `mensaje` para la persona usuaria:

| Estado | `codigo` | Cuándo ocurre |
|---|---|---|
| 400 | `entrada_bloqueada` | La descripción contiene instrucciones sospechosas (prompt injection) |
| 400 | `solicitud_invalida` | El cuerpo de la solicitud no se pudo leer (por ejemplo, texto que no está en UTF-8) |
| 422 | `entrada_invalida` | Falta la descripción o está vacía (incluye `campos` con el detalle) |
| 502 | `respuesta_invalida` | El modelo no devolvió una propuesta con el formato esperado |
| 502 | `modelo_no_disponible` | Falló la consulta al proveedor del modelo |
| 503 | `servicio_no_configurado` | Falta la clave del modelo |
| 404 / 405 | `no_encontrado` / `metodo_no_permitido` | Ruta inexistente o método no permitido |
| 500 | `error_interno` | Error no previsto (sin exponer detalles internos) |

## Interfaz web

Con los servicios levantados, abra http://127.0.0.1:8000/ en el navegador. La página la sirve la misma API: se describe el negocio con sus propias palabras (o se elige uno de los tres ejemplos) y se obtienen las tablas propuestas, las fuentes del corpus, un diagrama de tablas y el script SQL con el estado de su validación.

- **Nombre de la base de datos:** la página propone uno con el formato `<palabra>_bd` (por ejemplo, `tienda_bd`), a partir de la primera palabra relevante de la descripción. Se puede editar; se limpia a minúsculas, sin tildes ni símbolos y con un máximo de 63 caracteres.
- **Copiar script:** copia solo las tablas, sin encabezado.
- **Descargar .sql:** entrega un archivo pensado para cargarlo en pgAdmin sobre una base de datos **nueva y vacía**. Trae en el encabezado las instrucciones de uso y el estado de la validación en PostgreSQL 17, y las tablas van dentro de una transacción (`BEGIN` y `COMMIT`).
- **Descargar PNG:** guarda el diagrama de tablas como imagen.

Para cargar el `.sql` con pgAdmin: cree una base con el nombre indicado en la página, abra su Query Tool, elija el archivo con «Open File» y ejecútelo con F5. La instalación de PostgreSQL y el recorrido completo, con capturas, están en la [guía de instalación y carga](docs/guia_instalacion_postgresql.pdf).

## Ejecución sin Docker (desarrollo)

```bash
python -m venv .venv
source .venv/Scripts/activate
```

En macOS o Linux, el segundo comando es `source .venv/bin/activate`. Luego instale las dependencias y cree el archivo de configuración (si ya lo creó antes, `-n` conserva el que tiene):

```bash
pip install -r requirements-dev.txt
cp -n .env.example .env
```

Complete `GEMINI_API_KEY` en `.env`. La API lee ese archivo de la raíz del repositorio de forma automática. Indexe el corpus y levante la API:

```bash
python -m src.rag_indexer
uvicorn api.main:app --reload
```

`python -m src.rag_indexer` indexa el corpus sin duplicar (se puede repetir) y muestra una búsqueda de prueba con los fragmentos recuperados y su fuente.

La API queda corriendo en esa terminal. Para consultarla (`/salud`, `/propuestas`), abra una segunda terminal; para detenerla, use `Ctrl+C`. La interfaz web también queda disponible en http://127.0.0.1:8000/. Sin Docker no hay PostgreSQL, por lo que la validación queda como `no_ejecutada`.

## Pruebas

Requieren el entorno de la sección anterior: el entorno virtual activo y las dependencias instaladas con `pip install -r requirements-dev.txt`. Desde la raíz del repositorio:

```bash
pytest -v
```

Las pruebas no llaman al modelo ni a una base real: usan un modelo simulado, embeddings falsos y una conexión simulada. Cubren la plantilla de prompts, la prevención de prompt injection, el indexador, la API y sus errores, los ejemplos de `/docs`, la interfaz web, el generador y el validador de SQL, la carga de la configuración, el singleton de los modelos y el registro de consultas.

## Seguridad

- **Prompt injection en tres capas:** (1) roles `system` y `human` separados; (2) los datos del usuario y el contexto recuperado van delimitados con etiquetas y el prompt los declara información, nunca instrucciones; (3) detección de patrones sospechosos, antes de llamar al modelo, tanto en la descripción como en los documentos recuperados. La detección es una lista de patrones: solo reconoce lo previsto, por eso no es la única defensa.
- **Del modelo a la base:** el SQL no lo escribe el modelo. Un generador propio valida nombres y tipos contra reglas estrictas y solo produce `CREATE TABLE` y `ALTER TABLE`. El script se ejecuta con un tiempo máximo y siempre se deshace.
- **Interfaz:** la página se sirve con una política de seguridad de contenido (`default-src 'self'`), sin scripts ni estilos en línea, y pinta los resultados como texto, no como HTML.
- **Secretos:** las claves viven solo en `.env`, que está en `.gitignore` y fuera de la imagen de Docker. `.env.example` no contiene valores reales.
- **Contenedor:** la API corre con un usuario sin privilegios, y la base no publica puertos hacia el exterior.

## Registro de consultas

Cada consulta exitosa agrega una línea a `logs/consultas.jsonl` con la fecha (en UTC), la pregunta, la latencia por etapa (búsqueda, modelo, procesamiento y validación), los tokens de entrada y salida y el costo estimado en dólares (con las tarifas de entrada y salida del modelo, por lo que es una estimación). Los eventos operativos (bloqueos, citas inválidas, fallas) van aparte, en `logs/eventos.jsonl`, sin la pregunta; ese archivo no se versiona.

El repositorio incluye 3 consultas de demostración en `logs/consultas.jsonl`. Sin Docker, las consultas nuevas se agregan a ese mismo archivo.

**Advertencia:** la pregunta se guarda en texto. No ingrese datos personales en las descripciones.

Con Docker, los registros viven en un volumen. Para verlos:

```bash
docker compose exec api cat /data/logs/consultas.jsonl
```

```bash
docker compose exec api cat /data/logs/eventos.jsonl
```

En Git Bash sobre Windows, anteponga `MSYS2_ARG_CONV_EXCL="*"` al comando para que la ruta no se convierta.

## Variables de entorno

| Variable | Uso | Obligatoria |
|---|---|---|
| `GEMINI_API_KEY` | Clave de la API de Gemini | Sí, para generar propuestas |
| `POSTGRES_PASSWORD` | Contraseña de la base de validación (solo Docker) | Sí, para validar el SQL |
| `ENTORNO` | `desarrollo` o `produccion` | No (por omisión `desarrollo`) |
| `VECTORSTORE_DIR`, `LOGS_DIR` | Carpetas del índice y de los registros | No (Docker las fija en volúmenes) |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` | Conexión a PostgreSQL | No (Docker las fija) |

## Estructura del repositorio

```
api/        FastAPI: rutas (main.py), errores (errores.py), ejemplos de /docs (ejemplos.py) e interfaz web (static/)
src/        Lógica: cadena RAG, prompts, seguridad, indexador, SQL, registro
corpus/     Documentos de buenas prácticas de diseño de bases de datos
tests/      Pruebas con pytest
docs/       Diagramas, justificación de decisiones y guía de instalación de PostgreSQL
logs/       Registro de consultas (.jsonl)
```

## Limitaciones

- El corpus tiene 7 documentos sobre buenas prácticas de diseño relacional: la propuesta es tan buena como lo que ese corpus cubre.
- La validación comprueba que el script cree las tablas en PostgreSQL; no evalúa si el diseño es el mejor para el negocio. Por eso la propuesta requiere revisión humana.
- Solo se diseñan bases nuevas; no se leen ni modifican bases existentes.
- Si la descripción es ambigua, el modelo puede dejar una tabla sin relación (en una prueba, los clientes de una ferretería quedaron sin vínculo con su sucursal hasta que la descripción lo dijo de forma explícita). Conviene indicar quién pertenece a quién.
- El diseño modela lo que la descripción dice: por ejemplo, una biblioteca descrita con libros y socios modela títulos, no ejemplares físicos.

## Marcas

PostgreSQL y su logo son marcas registradas de la PostgreSQL Community Association of Canada. Este proyecto no está afiliado ni respaldado por el proyecto PostgreSQL.