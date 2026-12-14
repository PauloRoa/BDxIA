// diagrama.js
// Dibuja en SVG el diagrama de relaciones a partir de las tablas que devuelve
// la API. Cada tabla es una ficha con sus columnas, etiquetas PK y FK, y cada
// clave foranea una flecha hacia la columna que referencia. Todo el texto se
// inserta con textContent. Tambien exporta el dibujo a PNG: diagramaComoPng
// recorre el SVG ya pintado y lo repite en un canvas con los estilos que el
// navegador calculo desde el CSS, que sigue siendo la unica fuente de colores y
// tipografias. No se carga el SVG como imagen porque la politica de seguridad
// solo permite recursos del mismo origen.
// Limitacion: las tablas se ordenan en una cuadricula de 3 columnas y una linea
// puede pasar por detras de una caja si une tablas no contiguas de la misma fila.

const SVG_NS = "http://www.w3.org/2000/svg";

const ANCHO_MINIMO = 190;
const ALTO_CABECERA = 30;
const ALTO_FILA = 22;
const ESPACIO_X = 110;
const ESPACIO_Y = 50;
const MARGEN = 20;
// Margen izquierdo amplio: por ahi pasan las lineas entre tablas de una misma columna
const MARGEN_IZQUIERDO = 70;
// Margen derecho: espacio para el bucle de una clave que apunta a su propia tabla
const MARGEN_DERECHO = 60;
const TABLAS_POR_FILA = 3;
const PX_POR_CARACTER = 7.2;
// Espacio a la izquierda del nombre de columna, reservado para la etiqueta PK o FK
const SANGRIA_NOMBRE = 60;
const RADIO_CAJA = 6;
const ESCALA_PNG = 2;

function nodoSvg(etiqueta, atributos, clase) {
  const nodo = document.createElementNS(SVG_NS, etiqueta);
  for (const [clave, valor] of Object.entries(atributos || {})) {
    nodo.setAttribute(clave, String(valor));
  }
  if (clase) nodo.setAttribute("class", clase);
  return nodo;
}

function textoSvg(texto, x, y, clase, ancla) {
  const nodo = nodoSvg("text", { x, y }, clase);
  if (ancla) nodo.setAttribute("text-anchor", ancla);
  nodo.textContent = texto;
  return nodo;
}

// Las formas con esquinas redondeadas se dibujan como rutas y no como rect con
// rx, para que el exportador a PNG solo tenga que entender rutas y poligonos
function rectRedondeado(x, y, ancho, alto, r) {
  return (
    `M ${x + r} ${y} H ${x + ancho - r} Q ${x + ancho} ${y} ${x + ancho} ${y + r} ` +
    `V ${y + alto - r} Q ${x + ancho} ${y + alto} ${x + ancho - r} ${y + alto} ` +
    `H ${x + r} Q ${x} ${y + alto} ${x} ${y + alto - r} V ${y + r} Q ${x} ${y} ${x + r} ${y} Z`
  );
}

// Cabecera con las esquinas superiores redondeadas y las inferiores rectas
function cabeceraRedondeada(x, y, ancho, alto, r) {
  return (
    `M ${x} ${y + alto} V ${y + r} Q ${x} ${y} ${x + r} ${y} ` +
    `H ${x + ancho - r} Q ${x + ancho} ${y} ${x + ancho} ${y + r} V ${y + alto} Z`
  );
}

// El ancho se estima por cantidad de caracteres: medir el texto real no es
// posible mientras la seccion de resultados sigue oculta
function medirTabla(tabla) {
  let ancho = Math.max(ANCHO_MINIMO, tabla.nombre.length * 9 + 24);
  for (const columna of tabla.columnas) {
    const largo = columna.nombre.length + columna.tipo.length;
    ancho = Math.max(ancho, SANGRIA_NOMBRE + largo * PX_POR_CARACTER + 24);
  }
  return { ancho: Math.ceil(ancho), alto: ALTO_CABECERA + tabla.columnas.length * ALTO_FILA };
}

// Reparte las tablas en una cuadricula y calcula el tamano total del dibujo
function disponer(tablas) {
  const cajas = tablas.map((tabla, i) => ({
    tabla,
    fila: Math.floor(i / TABLAS_POR_FILA),
    columna: i % TABLAS_POR_FILA,
    ...medirTabla(tabla),
  }));

  const anchos = Array(Math.min(TABLAS_POR_FILA, cajas.length)).fill(0);
  const altos = Array(Math.ceil(cajas.length / TABLAS_POR_FILA)).fill(0);
  for (const caja of cajas) {
    anchos[caja.columna] = Math.max(anchos[caja.columna], caja.ancho);
    altos[caja.fila] = Math.max(altos[caja.fila], caja.alto);
  }

  const xs = [];
  let x = MARGEN_IZQUIERDO;
  for (const ancho of anchos) {
    xs.push(x);
    x += ancho + ESPACIO_X;
  }
  const ys = [];
  let y = MARGEN;
  for (const alto of altos) {
    ys.push(y);
    y += alto + ESPACIO_Y;
  }

  for (const caja of cajas) {
    caja.x = xs[caja.columna];
    caja.y = ys[caja.fila];
    // Borde derecho de la columna completa: las lineas usan el hueco que sigue
    caja.xDerecha = xs[caja.columna] + anchos[caja.columna];
  }

  return {
    cajas,
    ancho: x - ESPACIO_X + MARGEN_DERECHO,
    alto: y - ESPACIO_Y + MARGEN,
  };
}

// Altura del centro de una columna dentro de su caja; si no existe, el titulo
function yFila(caja, nombreColumna) {
  const i = caja.tabla.columnas.findIndex((c) => c.nombre === nombreColumna);
  if (i === -1) return caja.y + ALTO_CABECERA / 2;
  return caja.y + ALTO_CABECERA + i * ALTO_FILA + ALTO_FILA / 2;
}

// Linea ortogonal con un tramo vertical dentro del hueco entre columnas, para
// no cruzar las cajas vecinas, y una punta de flecha en la columna referenciada
function trazarRelacion(origen, fk, destino, orden) {
  const grupo = nodoSvg("g");
  const yOrigen = yFila(origen, fk.columna);
  const yDestino = yFila(destino, fk.columna_destino);
  // Cada linea se corre un poco para que las que comparten canal no se tapen
  const desvio = ((orden % 4) - 1.5) * 8;

  let ruta;
  let xPunta;
  let haciaDerecha;

  if (origen === destino) {
    const x = origen.x + origen.ancho;
    const salida = 30 + (orden % 4) * 8;
    ruta = `M ${x} ${yOrigen} H ${x + salida} V ${yDestino} H ${x}`;
    xPunta = x;
    haciaDerecha = false;
  } else if (destino.columna > origen.columna) {
    const salida = origen.x + origen.ancho;
    const canal = destino.x - ESPACIO_X / 2 + desvio;
    ruta = `M ${salida} ${yOrigen} H ${canal} V ${yDestino} H ${destino.x}`;
    xPunta = destino.x;
    haciaDerecha = true;
  } else if (destino.columna < origen.columna) {
    const canal = destino.xDerecha + ESPACIO_X / 2 + desvio;
    const llegada = destino.x + destino.ancho;
    ruta = `M ${origen.x} ${yOrigen} H ${canal} V ${yDestino} H ${llegada}`;
    xPunta = llegada;
    haciaDerecha = false;
  } else {
    // Misma columna: la linea rodea por la izquierda
    const canal = origen.x - ESPACIO_X / 2 + desvio;
    ruta = `M ${origen.x} ${yOrigen} H ${canal} V ${yDestino} H ${destino.x}`;
    xPunta = destino.x;
    haciaDerecha = true;
  }

  const dx = haciaDerecha ? -9 : 9;
  const puntos = `${xPunta},${yDestino} ${xPunta + dx},${yDestino - 5} ${xPunta + dx},${yDestino + 5}`;

  grupo.appendChild(nodoSvg("path", { d: ruta }, "er-linea"));
  grupo.appendChild(nodoSvg("polygon", { points: puntos }, "er-marca"));
  return grupo;
}

function dibujarCaja(caja) {
  const { tabla, x, y, ancho, alto } = caja;
  const grupo = nodoSvg("g");

  grupo.appendChild(nodoSvg("path", { d: rectRedondeado(x, y, ancho, alto, RADIO_CAJA) }, "er-caja"));
  grupo.appendChild(
    nodoSvg("path", { d: cabeceraRedondeada(x, y, ancho, ALTO_CABECERA, RADIO_CAJA) }, "er-cabecera")
  );
  grupo.appendChild(textoSvg(tabla.nombre, x + 12, y + 20, "er-titulo"));

  const columnasFk = new Set(tabla.claves_foraneas.map((fk) => fk.columna));
  tabla.columnas.forEach((columna, i) => {
    const arriba = y + ALTO_CABECERA + i * ALTO_FILA;

    const marcas = [];
    if (columna.clave_primaria) marcas.push("PK");
    if (columnasFk.has(columna.nombre)) marcas.push("FK");
    if (marcas.length > 0) {
      const etiqueta = marcas.join(",");
      const anchoChip = Math.round(etiqueta.length * 6.2 + 10);
      grupo.appendChild(
        nodoSvg("path", { d: rectRedondeado(x + 8, arriba + 4, anchoChip, 14, 4) }, "er-chip")
      );
      grupo.appendChild(
        textoSvg(etiqueta, x + 8 + anchoChip / 2, arriba + 14.5, "er-chip-texto", "middle")
      );
    }

    const clase = columna.clave_primaria ? "er-columna er-pk" : "er-columna";
    grupo.appendChild(textoSvg(columna.nombre, x + SANGRIA_NOMBRE, arriba + 15, clase));
    grupo.appendChild(textoSvg(columna.tipo, x + ancho - 8, arriba + 15, "er-tipo", "end"));
  });

  return grupo;
}

function dibujarDiagrama(tablas, contenedor) {
  contenedor.replaceChildren();

  if (tablas.length === 0) {
    const aviso = document.createElement("p");
    aviso.textContent = "No hay tablas para dibujar.";
    contenedor.appendChild(aviso);
    return;
  }

  const { cajas, ancho, alto } = disponer(tablas);
  const porNombre = new Map(cajas.map((caja) => [caja.tabla.nombre, caja]));

  const svg = nodoSvg("svg", {
    viewBox: `0 0 ${ancho} ${alto}`,
    width: ancho,
    height: alto,
    role: "img",
    "aria-label": "Diagrama de relaciones entre las tablas propuestas",
  });

  // Las lineas se dibujan primero para que las cajas queden por encima
  const relaciones = nodoSvg("g");
  let orden = 0;
  for (const caja of cajas) {
    for (const fk of caja.tabla.claves_foraneas) {
      const destino = porNombre.get(fk.tabla_destino);
      // Una referencia a una tabla que no existe en la propuesta no se dibuja
      if (!destino) continue;
      relaciones.appendChild(trazarRelacion(caja, fk, destino, orden));
      orden += 1;
    }
  }
  svg.appendChild(relaciones);

  for (const caja of cajas) {
    svg.appendChild(dibujarCaja(caja));
  }

  contenedor.appendChild(svg);
}

// Exportacion a PNG

// Convierte "x1,y1 x2,y2 ..." en una forma cerrada para el canvas
function poligono(puntos) {
  const forma = new Path2D();
  puntos
    .trim()
    .split(/\s+/)
    .forEach((par, i) => {
      const [x, y] = par.split(",").map(Number);
      if (i === 0) forma.moveTo(x, y);
      else forma.lineTo(x, y);
    });
  forma.closePath();
  return forma;
}

const ALINEACION_CANVAS = { end: "right", middle: "center" };

// Repite en el canvas un nodo del SVG con los estilos que calculo el navegador
function pintarNodo(ctx, nodo) {
  const estilo = getComputedStyle(nodo);

  if (nodo.tagName === "text") {
    ctx.font = `${estilo.fontWeight} ${estilo.fontSize} ${estilo.fontFamily}`;
    ctx.fillStyle = estilo.fill;
    ctx.textAlign = ALINEACION_CANVAS[nodo.getAttribute("text-anchor")] || "left";
    ctx.textBaseline = "alphabetic";
    ctx.fillText(
      nodo.textContent,
      Number(nodo.getAttribute("x")),
      Number(nodo.getAttribute("y"))
    );
    return;
  }

  const forma =
    nodo.tagName === "path"
      ? new Path2D(nodo.getAttribute("d"))
      : poligono(nodo.getAttribute("points"));

  if (estilo.fill !== "none") {
    ctx.fillStyle = estilo.fill;
    ctx.fill(forma);
  }
  if (estilo.stroke !== "none") {
    ctx.strokeStyle = estilo.stroke;
    ctx.lineWidth = parseFloat(estilo.strokeWidth);
    ctx.stroke(forma);
  }
}

// Devuelve una promesa con el PNG del diagrama como Blob. El fondo es blanco y
// la resolucion el doble de la pantalla, para que se vea nitido al imprimir
function diagramaComoPng(svg) {
  const ancho = Number(svg.getAttribute("width"));
  const alto = Number(svg.getAttribute("height"));

  const lienzo = document.createElement("canvas");
  lienzo.width = Math.round(ancho * ESCALA_PNG);
  lienzo.height = Math.round(alto * ESCALA_PNG);

  const ctx = lienzo.getContext("2d");
  ctx.scale(ESCALA_PNG, ESCALA_PNG);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, ancho, alto);

  // querySelectorAll respeta el orden del documento: lineas, cajas y textos
  for (const nodo of svg.querySelectorAll("path, polygon, text")) {
    pintarNodo(ctx, nodo);
  }

  return new Promise((resolver, rechazar) => {
    lienzo.toBlob((blob) => {
      if (blob) resolver(blob);
      else rechazar(new Error("No se pudo generar la imagen."));
    }, "image/png");
  });
}