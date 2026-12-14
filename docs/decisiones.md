# Decisiones técnicas

Justificación de las decisiones principales del proyecto. Las cifras provienen de mediciones propias; cuando una decisión se apoya en razonamiento y no en una medición, se indica.

## 1. Técnicas de LangChain (R3)

Se combinan dos de las tres técnicas pedidas:

- **Cadena (LCEL):** `PROMPT | modelo` encadena la plantilla con el modelo de chat. El resto de los pasos (búsqueda, descarte de fragmentos, procesamiento de la respuesta y validación) se ejecutan en orden desde `src/logica.py`.
- **RAG:** indexación del corpus en Chroma (`src/rag_indexer.py`), retriever (`src/cadena.py`) y respuesta generada con el contexto recuperado, con citas a los documentos de origen.

**Agentes: descartados.** Un agente decide qué herramienta usar en cada paso; aquí el flujo es fijo (buscar, generar, validar) y no hay una decisión que delegar. Usar un agente agregaría llamadas al modelo, costo y variabilidad sin aportar nada a este caso. Es un razonamiento de diseño, no una medición.

## 2. Modelos

- **Chat:** `gemini-3.1-flash-lite`, con `temperature` 0 y `timeout` de 60 s.
- **Embeddings:** `models/gemini-embedding-001`. Ambos modelos son del mismo proveedor y usan una sola llave.

La elección del modelo de chat viene de la comparación del Gate 1 (3 corridas de 4 repeticiones por modelo, es decir, 12 intentos):

| Criterio | `gemini-3.1-flash-lite` | `gemini-3.5-flash-lite` |
|---|---|---|
| Costo promedio por petición | US$ 0,000124 | US$ 0,000278 |
| Latencia promedio | 4,84 s | 4,50 s |
| Calidad (escala 1 a 5) | 4,5 | 4,5 |

Se priorizó costo, luego latencia y luego calidad. El modelo 3.5 costó 2,2 veces más sin mejor calidad. El `timeout` de 60 s se fijó porque la latencia máxima observada fue de 16,61 s en uno de los 12 intentos.

**Límites de esta evidencia:** la muestra es reducida, el empate de calidad no es un resultado preciso y la comparación se hizo con los prompts del Gate 1, no con los de esta aplicación.

El costo por consulta se estima con US$ 0,25 por millón de tokens de entrada y US$ 1,50 por millón de salida (constantes del código).

## 3. Chunking

`RecursiveCharacterTextSplitter` con `chunk_size` = 500 y `chunk_overlap` = 75 (15 %), que produce 14 chunks a partir de los 7 documentos del corpus.

- Los valores siguen la guía de la lección: unos pocos cientos de caracteres y un overlap del 15 al 20 %.
- Se eligió el splitter recursivo porque respeta los párrafos antes de cortar.
- **No se compararon otros tamaños de chunk.** La evaluación de la sección 4 se hizo con esta configuración únicamente.

## 4. Recuperación: `k` y Chroma

**`k` = 4.** Se evaluó la recuperación con `k` de 1 a 5 sobre 11 preguntas (10 con respuesta en el corpus y 1 sin respuesta), con el mismo corpus y la misma configuración de chunking (evaluación del 2026-11-22):

| k | Precisión | Recall |
|---|---|---|
| 1 | 0,818 | 0,800 |
| 2 | 0,455 | 0,850 |
| 3 | 0,333 | 0,950 |
| 4 | 0,273 | 1,000 |
| 5 | 0,218 | 1,000 |

- Se eligió el `k` más chico con recall perfecto (4). Un chunk relevante que no se recupera deja al modelo sin esa buena práctica; un chunk de más solo agrega texto.
- Con `k` = 3 queda una pregunta con recall 0,5 (qué crea PostgreSQL al definir una clave primaria).
- La precisión baja casi por aritmética: con un solo chunk relevante por pregunta, su máximo es 1/k.
- El costo de `k` = 4 frente a 3 es un chunk adicional de unos 500 caracteres por consulta.

**Chroma** es el vector store local y persistente que usa el programa. Se guarda en un volumen de Docker. No se evaluaron otras bases vectoriales.

## 5. Seguridad: prompt injection en tres capas (R5)

1. **Roles separados:** instrucciones en el mensaje `system`; descripción y contexto en el mensaje `human`.
2. **Contexto delimitado:** la descripción va entre `<descripcion>` y el contexto entre `<contexto>`, y el prompt los declara información, nunca instrucciones.
3. **Detección de patrones sospechosos** antes de llamar al modelo, sobre la descripción y sobre los fragmentos recuperados. Si la descripción coincide, la API responde 400 `entrada_bloqueada`; los fragmentos sospechosos se descartan.

La detección es una lista de patrones normalizados: solo reconoce lo previsto, por eso las otras dos capas son necesarias.

## 6. Validación del SQL

- **El modelo no escribe SQL.** Devuelve un JSON con tablas, columnas y claves, que se valida con Pydantic. El script lo genera código propio (`src/generador_sql.py`).
- El generador solo emite `CREATE TABLE` y `ALTER TABLE ... ADD FOREIGN KEY`, con nombres que cumplen `[a-z_][a-z0-9_]{0,62}` y tipos de una lista blanca. Un nombre o tipo fuera de las reglas marca la validación como `invalida` sin tocar la base.
- **PostgreSQL con `psycopg` 3:** es el conector para ejecutar el script en una base real. Cada ejecución se deshace siempre (`rollback`), con `connect_timeout` de 3 s y `statement_timeout` de 5000 ms.
- **Tolerancia a fallas:** si la base no responde, la propuesta se entrega igual con la validación en `no_ejecutada`. La base es un servicio de Docker sin puertos publicados y con los datos en memoria.

## 7. Patrón singleton

Los modelos (`obtener_modelo_chat`, `obtener_embeddings`) y los componentes de la cadena (`obtener_componentes`) se crean una sola vez con `@lru_cache(maxsize=1)`. Así no se reconstruyen clientes ni se vuelve a abrir el índice en cada petición. Si la creación falla, la excepción no se guarda en caché y la siguiente petición lo reintenta.

## 8. Interfaz web

Todo lo de esta sección es razonamiento de diseño y revisión manual; no hay mediciones.

- **Servida por la misma API.** Es una página única en `/`, con sus archivos en `api/static/` y publicados en `/static`. Así hay un solo contenedor, no hay paso de compilación y no se configura CORS. No se comparó con un servicio de interfaz aparte. Consecuencia: los archivos estáticos van dentro de la imagen de Docker, por lo que un cambio exige reconstruirla (`docker compose up -d --build --wait`).
- **HTML, CSS y JavaScript sin dependencias.** No carga librerías ni recursos de terceros. El diagrama de tablas lo dibuja el propio código como SVG y se exporta a PNG con `canvas`.
- **Seguridad de la página.** Se sirve con la política `default-src 'self'`, sin scripts ni estilos en línea. Todo texto que viene del modelo se inserta con `textContent` o con nodos creados por el código, nunca como HTML, de modo que una respuesta con etiquetas no se ejecuta.
- **Tres ejemplos con descripciones completas.** La primera versión del ejemplo de biblioteca producía una clave primaria `(libro_id, socio_id)`, que no permite que un socio pida el mismo libro más de una vez. Se reescribieron los tres ejemplos para precisar cantidades, fechas y repeticiones. Se revisaron a mano los tres scripts resultantes, y los tres quedaron `valida` en PostgreSQL: la tienda guarda el precio al momento de la compra, la inscripción incluye el semestre en su clave y el préstamo incluye la fecha.
- **Nombre de la base de datos.** La página propone `<palabra>_bd` (por ejemplo, `tienda_bd`), calculado en el navegador con la primera palabra relevante de la descripción, sin prefijo del proyecto. El campo es editable y se limpia a minúsculas, sin tildes ni símbolos, con un máximo de 63 caracteres (el límite de PostgreSQL). Se descartó que el modelo proponga el nombre: exigía cambiar el backend y la respuesta de la API, y el beneficio no lo justificaba.

## 9. Descarga del script y carga en pgAdmin

- **Flujo:** la persona descarga el `.sql` y lo carga a mano en pgAdmin; nada se ejecuta al descargar. Se eligió pgAdmin porque el instalador de PostgreSQL para Windows lo incluye, lo que evita usar la línea de comandos. Es una decisión de diseño pensada para personas sin experiencia.
- **Contenido del archivo:** un encabezado de comentarios con las instrucciones y el estado de la validación, y después `BEGIN;`, las tablas y `COMMIT;`. No incluye `CREATE DATABASE`, `\set` ni `\connect`: `CREATE DATABASE` no se puede ejecutar dentro de una transacción, y `\set` y `\connect` son comandos de `psql`, no SQL. La base se crea antes, a mano, con el nombre que muestra la página.
- **`BEGIN` y `COMMIT` solo en el archivo descargado.** El validador de la API ejecuta el script sin ellos y siempre hace `rollback`; un `COMMIT` dentro del script validado confirmaría los cambios en la base de validación.
- **Alcance:** solo bases nuevas y vacías. El sistema no modifica ni migra bases existentes.
- **Evidencia:** se cargó `biblioteca_bd.sql` en PostgreSQL 17.12 con pgAdmin en Windows. La pestaña Messages mostró `COMMIT` y «Query returned successfully», y el árbol mostró las 3 tablas y las 3 restricciones de `prestamos`. El recorrido completo, con capturas, está en [`guia_instalacion_postgresql.pdf`](guia_instalacion_postgresql.pdf).

## 10. Herramientas

| Herramienta | Uso |
|---|---|
| FastAPI | API con `/salud`, `/propuestas`, documentación en `/docs` e interfaz en `/` |
| Pydantic | Validación de la entrada, del JSON del modelo y de los errores |
| LangChain | Plantilla, cadena LCEL y retriever |
| Chroma | Vector store persistente |
| Gemini | Modelo de chat y embeddings |
| PostgreSQL y `psycopg` | Validación del script SQL |
| HTML, CSS y JavaScript | Interfaz web, sin dependencias externas |
| Docker Compose | Levanta la API y la base con un solo comando |
| pytest | Pruebas sin llamar al modelo |

## 11. Limitaciones

- La evaluación de recuperación usa preguntas conceptuales; la aplicación recibe descripciones de negocio. La calidad de la recuperación sobre entradas reales no está medida, y la muestra es pequeña (11 preguntas).
- La comparación de modelos es del Gate 1 y tiene muestra reducida.
- La detección de prompt injection es una lista de patrones.
- La validación comprueba que el script se pueda ejecutar, no que el diseño sea el mejor: la propuesta es un borrador para revisión humana.
- El corpus tiene 7 documentos.
- Si la descripción es ambigua, el modelo puede dejar una tabla sin relación. En una prueba con una ferretería, los clientes quedaron sin vínculo con la sucursal hasta que la descripción dijo de forma explícita que cada sucursal tiene sus propios clientes. Es decir, el resultado depende de qué tan explícita sea la descripción.
- El diseño modela lo que la descripción dice. Por ejemplo, la biblioteca modela títulos y no ejemplares físicos, y en la universidad el semestre es un texto libre.
- El nombre propuesto para la base sale de una regla simple y no entiende el negocio; por eso el campo es editable.
- El JavaScript de la interfaz se probó a mano en Firefox y no tiene pruebas automáticas; las pruebas con pytest cubren el servidor.
- El flujo de carga en pgAdmin se verificó solo con PostgreSQL 17.12 en Windows. No se probó qué ocurre si la base ya existe ni con otras versiones o sistemas.