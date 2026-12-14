// app.js
// Logica de la interfaz: envia la descripcion a POST /propuestas y pinta el
// resultado. Todo se inserta con textContent, nunca con innerHTML, porque el
// contenido lo genera un modelo de lenguaje. Los archivos .sql y .png se arman
// en el navegador con un Blob. El diagrama vive en diagrama.js.

const RUTA_API = "/propuestas";

// Largo maximo de un nombre de base de datos en PostgreSQL
const LARGO_MAXIMO_NOMBRE = 63;

// Sufijo de los nombres propuestos y nombre de respaldo si no hay palabra util
const SUFIJO_NOMBRE = "_bd";
const NOMBRE_RESPALDO = "nueva_bd";

// Version de PostgreSQL con que se valida. Debe coincidir con la imagen postgres
// del compose.yml y con la leyenda de index.html
const VERSION_POSTGRES = "17";

// Palabras que no sirven como nombre del negocio al proponer el nombre de la
// base. Van en minusculas y sin tildes. Se puede ampliar sin tocar el resto
const PALABRAS_VACIAS = new Set([
  "un", "una", "unos", "unas", "el", "la", "los", "las", "lo", "de", "del", "al",
  "a", "en", "y", "o", "e", "u", "mi", "mis", "su", "sus", "nuestro", "nuestra",
  "nuestros", "nuestras", "para", "por", "con", "sin", "que", "se", "es", "son",
  "hay", "tiene", "tienen", "sobre", "quiero", "necesito", "crear", "disenar",
  "modelar", "diseno", "sistema", "base", "bases", "datos", "bd", "gestion",
  "administracion", "control", "registro",
]);

// Nombres que Windows no permite como nombre de archivo
const RESERVADOS_WINDOWS = new Set([
  "con", "prn", "aux", "nul",
  ...Array.from({ length: 9 }, (_, i) => `com${i + 1}`),
  ...Array.from({ length: 9 }, (_, i) => `lpt${i + 1}`),
]);

// Texto que ve la persona para cada estado de validacion que devuelve la API
const ETIQUETAS = {
  valida: "Válida",
  invalida: "Inválida",
  no_ejecutada: "No ejecutada",
};

// Linea de estado del encabezado del archivo .sql. Solo texto fijo y en ASCII:
// el detalle del error de PostgreSQL puede traer saltos de linea y tildes, y un
// salto de linea cortaria el comentario y el resto se ejecutaria como SQL
const ESTADOS_ARCHIVO = {
  valida: `valida. PostgreSQL ${VERSION_POSTGRES} acepto el script.`,
  invalida: `INVALIDA. PostgreSQL ${VERSION_POSTGRES} rechazo el script: no lo ejecute sin revisarlo.`,
  no_ejecutada: `NO EJECUTADA. El script no se probo en PostgreSQL ${VERSION_POSTGRES}.`,
};

// Palabras clave del script, o un nombre en mayusculas con parametros opcionales,
// que es un tipo de dato. Los nombres de tablas y columnas van en minusculas, por
// lo que nunca coinciden. Primer grupo: clave. Segundo grupo: tipo
const PATRON_SQL =
  /(CREATE TABLE|ALTER TABLE|ADD FOREIGN KEY|REFERENCES|PRIMARY KEY|NOT NULL)|([A-Z][A-Z0-9_]*(?:\(\d+(?:,\s*\d+)?\))?)/g;

// Script y estado de validacion del ultimo borrador generado. Se guardan aparte
// porque la persona puede editar el cuadro de texto despues de generar
let scriptActual = "";
let estadoActual = "no_ejecutada";

const el = (id) => document.getElementById(id);

// Crea un elemento con texto seguro y, si se indica, una clase
function crear(etiqueta, texto, clase) {
  const nodo = document.createElement(etiqueta);
  if (texto !== undefined) nodo.textContent = texto;
  if (clase) nodo.className = clase;
  return nodo;
}

function sinTildes(texto) {
  return texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

// Deja un texto libre como nombre seguro: minusculas, sin tildes y solo letras,
// numeros y guion bajo. Sirve como nombre de base de datos y de archivo, y el
// texto de la persona nunca llega al archivo sin pasar por aqui
function limpiarNombre(texto) {
  let nombre = sinTildes(texto)
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  if (nombre === "") return NOMBRE_RESPALDO;

  // Un nombre que empieza con numero obligaria a usar comillas en SQL
  if (/^[0-9]/.test(nombre)) nombre = `bd_${nombre}`;

  nombre = nombre.slice(0, LARGO_MAXIMO_NOMBRE).replace(/_+$/g, "");
  if (RESERVADOS_WINDOWS.has(nombre)) nombre = `${nombre}${SUFIJO_NOMBRE}`;
  return nombre;
}

// Propone un nombre corto: la primera palabra significativa de la descripcion
// mas el sufijo. Es una heuristica y a veces acierta a medias, por eso la
// persona puede cambiarlo en el campo de la pagina
function sugerirNombre(descripcion) {
  const palabras = sinTildes(descripcion).split(/[^a-z0-9]+/);
  const principal = palabras.find((p) => p !== "" && !PALABRAS_VACIAS.has(p));
  if (!principal) return NOMBRE_RESPALDO;

  const maximo = LARGO_MAXIMO_NOMBRE - SUFIJO_NOMBRE.length;
  return limpiarNombre(`${principal.slice(0, maximo)}${SUFIJO_NOMBRE}`);
}

// Nombre que la persona dejo en el campo, ya limpio. Se muestra de vuelta en el
// campo para que vea exactamente lo que se uso
function nombreElegido() {
  const nombre = limpiarNombre(el("nombre-bd").value);
  el("nombre-bd").value = nombre;
  return nombre;
}

// Arma el archivo .sql: encabezado con los pasos para pgAdmin y las tablas dentro
// de una transaccion. La transaccion se agrega solo aqui y no en el script que
// valida la API, porque un COMMIT alli romperia la garantia de que la validacion
// siempre termina en rollback
function armarArchivoSql(script, estado, base) {
  const encabezado = [
    "-- BDxIA: base de datos generada por un modelo de lenguaje.",
    "-- Es un borrador: una persona debe revisarlo antes de usarlo.",
    `-- Validacion en PostgreSQL ${VERSION_POSTGRES}: ${ESTADOS_ARCHIVO[estado] || ESTADOS_ARCHIVO.no_ejecutada}`,
    "--",
    "-- Este archivo crea las tablas en una base de datos NUEVA y vacia.",
    "-- No esta pensado para modificar una base que ya existe.",
    "--",
    "-- Uso con pgAdmin:",
    `--   1. Clic derecho en Databases > Create > Database. Nombre: ${base}`,
    "--   2. Clic derecho en esa base > Query Tool. Luego Open File y elija este archivo.",
    "--   3. Ejecute con F5 (Execute script).",
    "--",
    "-- Las tablas van dentro de una transaccion (BEGIN y COMMIT).",
  ].join("\n");

  return [encabezado, "", "BEGIN;", script.replace(/\n+$/, ""), "COMMIT;", ""].join("\n");
}

// Descarga un Blob con un enlace temporal que lleva el atributo download
function descargarArchivo(contenido, nombre) {
  const direccion = URL.createObjectURL(contenido);
  const enlace = document.createElement("a");
  enlace.href = direccion;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();

  // La direccion se libera despues, para no cortar la descarga en curso
  setTimeout(() => URL.revokeObjectURL(direccion), 1000);
}

// Cambia el texto de un boton por unos segundos y luego lo restaura
function avisarEnBoton(boton, aviso, original) {
  boton.textContent = aviso;
  setTimeout(() => {
    boton.textContent = original;
  }, 2000);
}

function mostrarError(mensaje) {
  el("mensaje-error").textContent = mensaje;
  el("error").hidden = false;
  el("resultado").hidden = true;
}

// Convierte el cuerpo de error de la API en un texto legible
function textoDeError(cuerpo) {
  let texto = cuerpo.mensaje || "Ocurrió un error inesperado.";
  if (Array.isArray(cuerpo.campos) && cuerpo.campos.length > 0) {
    const detalle = cuerpo.campos.map((c) => `${c.campo}: ${c.problema}`).join("; ");
    texto += ` (${detalle})`;
  }
  return texto;
}

function pintarTablas(tablas) {
  const contenedor = el("tablas");
  contenedor.replaceChildren();

  if (tablas.length === 0) {
    contenedor.appendChild(crear("p", "El servicio no propuso tablas para esta descripción."));
    return;
  }

  for (const tabla of tablas) {
    const tarjeta = crear("div", undefined, "tarjeta");
    tarjeta.appendChild(crear("h4", tabla.nombre));

    const grilla = document.createElement("table");
    const cabecera = grilla.createTHead().insertRow();
    for (const titulo of ["Columna", "Tipo", "Clave primaria", "Obligatorio"]) {
      cabecera.appendChild(crear("th", titulo));
    }

    const cuerpo = grilla.createTBody();
    for (const columna of tabla.columnas) {
      const fila = cuerpo.insertRow();
      fila.appendChild(crear("td", columna.nombre));
      fila.appendChild(crear("td", columna.tipo));
      fila.appendChild(crear("td", columna.clave_primaria ? "Sí" : ""));
      fila.appendChild(crear("td", columna.obligatorio ? "Sí" : ""));
    }
    tarjeta.appendChild(grilla);

    if (tabla.claves_foraneas.length > 0) {
      const lista = crear("ul", undefined, "referencias");
      for (const fk of tabla.claves_foraneas) {
        lista.appendChild(
          crear("li", `${fk.columna} → ${fk.tabla_destino}.${fk.columna_destino}`)
        );
      }
      tarjeta.appendChild(lista);
    }

    contenedor.appendChild(tarjeta);
  }
}

function pintarFuentes(fuentes) {
  const lista = el("fuentes");
  lista.replaceChildren();

  if (fuentes.length === 0) {
    lista.appendChild(crear("li", "Sin fuentes citadas."));
    return;
  }
  for (const fuente of fuentes) {
    lista.appendChild(crear("li", fuente));
  }
}

// Muestra el script con numeros de linea y colores. Las coincidencias del patron
// se envuelven en span con textContent, nunca con innerHTML
function pintarScript(script) {
  const codigo = el("script");
  const numeros = el("numeros");
  codigo.replaceChildren();
  numeros.textContent = "";
  if (script === "") return;

  // Se ignoran los saltos finales para no numerar una linea vacia de mas
  const lineas = script.replace(/\n+$/, "").split("\n");
  numeros.textContent = lineas.map((_, i) => String(i + 1)).join("\n");

  const fragmento = document.createDocumentFragment();
  lineas.forEach((linea, i) => {
    let desde = 0;
    for (const coincidencia of linea.matchAll(PATRON_SQL)) {
      if (coincidencia.index > desde) {
        fragmento.append(linea.slice(desde, coincidencia.index));
      }
      const clase = coincidencia[1] ? "sql-clave" : "sql-tipo";
      fragmento.append(crear("span", coincidencia[0], clase));
      desde = coincidencia.index + coincidencia[0].length;
    }
    fragmento.append(linea.slice(desde));
    if (i < lineas.length - 1) fragmento.append("\n");
  });
  codigo.appendChild(fragmento);
}

function mostrarResultado(borrador, descripcion) {
  const estado = ETIQUETAS[borrador.validacion.estado]
    ? borrador.validacion.estado
    : "no_ejecutada";

  const insignia = el("validacion");
  insignia.textContent = ETIQUETAS[estado];
  insignia.className = `insignia ${estado}`;
  el("detalle").textContent = borrador.validacion.detalle || "";

  pintarTablas(borrador.tablas);
  pintarFuentes(borrador.fuentes);

  scriptActual = borrador.script_sql;
  estadoActual = estado;
  pintarScript(scriptActual);
  // Nombre propuesto para la base: la persona puede cambiarlo antes de descargar
  el("nombre-bd").value = sugerirNombre(descripcion);
  // Sin script no hay nada que copiar ni descargar
  el("copiar").disabled = scriptActual === "";
  el("descargar").disabled = scriptActual === "";

  const diagrama = el("diagrama");
  diagrama.replaceChildren();
  if (typeof dibujarDiagrama === "function") {
    dibujarDiagrama(borrador.tablas, diagrama);
  }
  // Sin dibujo no hay nada que exportar
  el("descargar-png").disabled = !diagrama.querySelector("svg");

  el("error").hidden = true;
  el("resultado").hidden = false;
}

async function generar(descripcion) {
  const respuesta = await fetch(RUTA_API, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    // fetch envia el cuerpo en UTF-8, por eso las tildes no presentan problema
    body: JSON.stringify({ descripcion }),
  });

  let cuerpo;
  try {
    cuerpo = await respuesta.json();
  } catch {
    throw new Error("La respuesta del servicio no tiene el formato esperado.");
  }

  if (!respuesta.ok) {
    throw new Error(textoDeError(cuerpo));
  }
  return cuerpo;
}

el("formulario").addEventListener("submit", async (evento) => {
  evento.preventDefault();

  const descripcion = el("descripcion").value.trim();
  if (descripcion === "") return;

  el("enviar").disabled = true;
  el("estado").textContent = "Generando borrador...";
  el("error").hidden = true;
  el("resultado").hidden = true;

  try {
    mostrarResultado(await generar(descripcion), descripcion);
  } catch (fallo) {
    // Un TypeError de fetch indica que no hubo conexion con el servicio
    mostrarError(
      fallo instanceof TypeError ? "No fue posible comunicarse con el servicio." : fallo.message
    );
  } finally {
    el("enviar").disabled = false;
    el("estado").textContent = "";
  }
});

// Los ejemplos solo cargan el texto: la persona decide cuando enviar
document.querySelectorAll(".ejemplos button").forEach((boton) => {
  boton.addEventListener("click", () => {
    el("descripcion").value = boton.dataset.texto;
    el("descripcion").focus();
  });
});

// Al salir del campo se muestra el nombre ya limpio
el("nombre-bd").addEventListener("change", nombreElegido);

el("copiar").addEventListener("click", async () => {
  const boton = el("copiar");
  try {
    await navigator.clipboard.writeText(scriptActual);
    avisarEnBoton(boton, "Copiado", "Copiar script");
  } catch {
    avisarEnBoton(boton, "No se pudo copiar", "Copiar script");
  }
});

el("descargar").addEventListener("click", () => {
  const base = nombreElegido();
  const contenido = armarArchivoSql(scriptActual, estadoActual, base);
  const archivo = new Blob([contenido], { type: "application/sql;charset=utf-8" });
  descargarArchivo(archivo, `${base}.sql`);
});

el("descargar-png").addEventListener("click", async () => {
  const boton = el("descargar-png");
  const svg = el("diagrama").querySelector("svg");
  if (!svg || typeof diagramaComoPng !== "function") return;

  try {
    descargarArchivo(await diagramaComoPng(svg), `${nombreElegido()}.png`);
  } catch {
    avisarEnBoton(boton, "No se pudo generar", "Descargar PNG");
  }
});