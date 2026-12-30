import * as maplibregl from "./vendor/maplibre-gl.mjs";

const CAPAS = {
  nse: { corto: "Índice NSE", titulo: "Índice NSE, de 0 a 100", nota: "Puntaje promedio de los hogares según su grupo, de E = 0 a AB = 100", unidad: " puntos", estimada: true },
  abc: { corto: "GSE alto (ABC1)", titulo: "Hogares ABC1", nota: "Suma de los grupos AB, C1a y C1b", unidad: " %", estimada: true },
  de: { corto: "GSE bajo (D y E)", titulo: "Hogares D y E", nota: "Suma de los grupos D y E", unidad: " %", estimada: true },
  top: { corto: "Grupo más probable", titulo: "Grupo más probable", nota: "Léelo con cuidado: casi siempre hay varios grupos mezclados. E y C1b casi no aparecen, aunque existan. Toca un lugar para ver el reparto completo", estimada: true, categoria: true },
  esc: { corto: "Escolaridad", titulo: "Años de escolaridad promedio", nota: "Personas de 18 años o más", unidad: " años" },
  ter: { corto: "Educación terciaria", titulo: "Con educación terciaria", nota: "Técnica superior, universitaria o postgrado, sobre personas de 18 años o más", unidad: " %" },
  pro: { corto: "Directivos y profesionales", titulo: "Directivos y profesionales", nota: "Sobre ocupados con ocupación declarada", unidad: " %" },
  int: { corto: "Internet fija", titulo: "Hogares con internet fija", nota: "Sobre el total de hogares", unidad: " %" },
  hac: { corto: "Hacinamiento", titulo: "Viviendas hacinadas", nota: "Sobre viviendas ocupadas con moradores presentes", unidad: " %" },
  arr: { corto: "Arriendo", titulo: "Hogares que arriendan", nota: "Con o sin contrato, sobre el total de hogares", unidad: " %" },
};
/* Los colores están en estilo.css, una vez por tema. */
const COLORES = [0, 1, 2, 3, 4, 5].map((i) => `c${i}`);
const GRUPOS = ["E", "D", "C3", "C2", "C1b", "C1a", "AB"];
const COLORES_GSE = GRUPOS.map((_, i) => `g${i}`);
const OBSERVADAS = Object.keys(CAPAS).filter((k) => !CAPAS[k].estimada);
/* Nombres de calles: capa externa y opcional. Si falla, el mapa sigue funcionando. */
const CALLES = {
  url: "https://tiles.openfreemap.org/planet",
  letras: "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
  // De menor a mayor importancia: las últimas tienen prioridad si chocan.
  niveles: [
    { id: "calles-menores", desde: 14, tam: 11, clases: ["minor", "residential", "unclassified", "living_street", "service"] },
    { id: "calles-medias", desde: 12.5, tam: 12, clases: ["secondary", "tertiary"] },
    { id: "calles-mayores", desde: 10.5, tam: 12.5, clases: ["motorway", "trunk", "primary"] },
  ],
};

const $ = (s) => document.querySelector(s);
const raiz = document.documentElement;
const tono = (nombre) => getComputedStyle(raiz).getPropertyValue(`--${nombre}`).trim();
const nf = new Intl.NumberFormat("es-CL");
const nf1 = new Intl.NumberFormat("es-CL", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const valor = (v, k) => (v == null ? "Sin dato" : nf1.format(v) + CAPAS[k].unidad);
const plural = (n, uno, varios) => `${nf.format(n)} ${n === 1 ? uno : varios}`;
const crear = (etiqueta, texto, clase) => {
  const e = document.createElement(etiqueta);
  if (texto != null) e.textContent = texto;
  if (clase) e.className = clase;
  return e;
};
const avisar = (texto, error = false) => {
  $("#nivel").textContent = texto;
  $("#nivel").classList.toggle("error", error);
};

const params = new URLSearchParams(location.search), pedida = params.get("capa");
let capa = pedida in CAPAS ? pedida : "nse";
let regiones, datos, meta, comunas, porCut, mapa, elegida = null, sobre = null;

/* Lee trozos del archivo si el servidor lo permite; si no (por ejemplo,
   python -m http.server), lo baja completo una sola vez.
   GitHub Pages puede responder con el archivo entero mientras no lo tiene en caché:
   como anuncia "Accept-Ranges", se reintenta antes de resignarse a bajarlo todo. */
async function abrirTeselas(protocolo, nombre) {
  const url = new URL(`${datos}/${nombre}.pmtiles`, document.baseURI).href;
  for (let intento = 1; ; intento++) {
    const control = new AbortController();
    const r = await fetch(url, { headers: { Range: "bytes=0-0" }, signal: control.signal });
    if (!r.ok) throw new Error(`${nombre}: ${r.status}`);
    if (r.status === 206) {
      control.abort();
      return `pmtiles://${url}`;
    }
    if (r.headers.get("Accept-Ranges") === "bytes" && intento < 5) {
      control.abort();
      await new Promise((ok) => setTimeout(ok, 400 * intento));
      continue;
    }
    protocolo.add(new pmtiles.PMTiles(new pmtiles.FileSource(new File([await r.blob()], nombre))));
    return `pmtiles://${nombre}`;
  }
}

const colorDe = (k) => CAPAS[k].categoria ? ["match", ["get", k], ...COLORES_GSE.flatMap((c, i) => [i, tono(c)]), tono("sin")] : [
  "case", ["==", ["typeof", ["get", k]], "number"],
  ["step", ["get", k], tono(COLORES[0]), ...meta.capas[k].cortes.flatMap((c, i) => [c, tono(COLORES[i + 1])])],
  tono("sin"),
];
const OPACIDAD = ["case", ["==", ["get", "poc"], 1], 0.4, 1];

function pintarLeyenda() {
  const { titulo, nota, categoria } = CAPAS[capa];
  $("#ley-colores").classList.toggle("grupos", !!categoria);
  if (categoria) {
    $("#ley-titulo").textContent = titulo;
    $("#ley-nota").textContent = `${nota}.`;
    $("#ley-colores").replaceChildren(...GRUPOS.map((g, i) => {
      const li = crear("li"), muestra = crear("i");
      muestra.style.background = `var(--${COLORES_GSE[i]})`;
      li.append(muestra, g);
      return li;
    }));
    return;
  }
  const { cortes, region } = meta.capas[capa];
  $("#ley-titulo").textContent = titulo;
  $("#ley-nota").textContent = `${nota}. Región: ${valor(region, capa)}${capa === "nse" ? `. Chile: ${valor(meta.nse_pais, "nse")}` : ""}`;
  const f = (n) => new Intl.NumberFormat("es-CL").format(n);
  $("#ley-colores").replaceChildren(...COLORES.map((color, i) => {
    const li = crear("li"), muestra = crear("i");
    muestra.style.background = `var(--${color})`;
    const texto = i === 0 ? `< ${f(cortes[0])}` : i === 5 ? `${f(cortes[4])} +` : `${f(cortes[i - 1])}`;
    li.append(muestra, texto);
    li.title = i === 0 ? `Menos de ${f(cortes[0])}` : i === 5 ? `${f(cortes[4])} o más` : `De ${f(cortes[i - 1])} a menos de ${f(cortes[i])}`;
    return li;
  }));
}

function cambiarCapa(k) {
  capa = k;
  const u = new URL(location.href);
  u.searchParams.set("capa", k);
  history.replaceState(history.state, "", u);
  for (const s of ["zonas", "manzanas"]) mapa.setPaintProperty(s, "fill-color", colorDe(k));
  pintarLeyenda();
  if (elegida) pintarFicha(elegida);
}

/* Cada región tiene su carpeta de datos; cambiar de región recarga la página. */
const carpeta = (region) => `datos/r${String(region).padStart(2, "0")}`;
function irARegion(region, codigo) {
  const u = new URL(location.pathname, location.href);
  u.searchParams.set("region", region);
  u.searchParams.set("capa", capa);
  if (codigo) u.searchParams.set("codigo", codigo);
  location.assign(u);
}

/* Código INE de manzana: comuna (5), distrito (2), área (1), zona o localidad (3), manzana o entidad (3).
   El de zona no lleva área: comuna (5), distrito (2), zona (3).
   En las regiones 1 a 9 la comuna tiene 4 dígitos, porque el INE omite el cero inicial. */
function identificar(p) {
  const id = p.id.padStart(p.t === "zona" ? 10 : 14, "0");
  const n = (a, b) => Number(id.slice(a, b)), comuna = porCut.get(p.cut).comuna;
  if (p.t === "entidad_rural") return { nombre: p.nom, lugar: `${comuna}, entidad rural` };
  if (p.t === "aldea") return { nombre: `Aldea ${p.nom}`, lugar: comuna };
  if (p.t === "zona") return { nombre: `Zona ${n(7, 10)}`, lugar: `${comuna}, distrito ${n(5, 7)}` };
  return { nombre: `Manzana ${n(11, 14)}`, lugar: p.nom ? `${comuna}, aldea ${p.nom}` : `${comuna}, distrito ${n(5, 7)}, zona ${n(8, 11)}` };
}

/* "21,183,…" en décimas de punto: siete grupos y luego mín. y máx. de ABC1, de D y E y del índice NSE. */
const leerGse = (p) => (p.g ? p.g.split(",").map((v) => v / 10) : null);
const rango = (a, b) => `${nf.format(Math.round(a))} % y ${nf.format(Math.round(b))} %`;

/* Puntaje sobre una escala de 0 a 100: la banda es el margen de error y la raya, el promedio de Chile. */
function bloqueNse(p, c, d) {
  const caja = crear("div", null, "nse"), n0 = (v) => nf.format(Math.round(v));
  const puntaje = crear("p", null, "puntaje"), escala = crear("div", null, "escala"), min = d[11], max = d[12];
  puntaje.append(crear("b", n0(p.nse)), " de 100 puntos");
  const banda = crear("i", null, "banda"), punto = crear("i", null, "punto"), pais = crear("i", null, "pais");
  banda.style.cssText = `left:${min}%;width:${max - min}%`;
  punto.style.left = `${p.nse}%`;
  pais.style.left = `${meta.nse_pais}%`;
  escala.append(banda, pais, punto);
  escala.setAttribute("aria-hidden", "true");
  const lista = crear("ul");
  for (const [nombre, v] of [["Comuna", c.nse], ["Región", meta.capas.nse.region], ["Chile", meta.nse_pais]]) {
    const li = crear("li", `${nombre} `);
    li.append(crear("b", v == null ? "s/d" : n0(v)));
    lista.append(li);
  }
  caja.append(crear("h3", "Índice NSE (estimado)"), puntaje, escala, lista,
    crear("p", `Con el margen de error, estaría entre ${n0(min)} y ${n0(max)}. La raya marca el promedio de Chile.`, "ayuda"));
  return caja;
}

function bloqueGse(p, c) {
  const caja = crear("section", null, "gse"), d = leerGse(p);
  if (d) caja.append(bloqueNse(p, c, d));
  caja.append(crear("h3", d ? "De qué grupos se compone" : "Nivel socioeconómico (estimado)"));
  if (!d) {
    caja.append(crear("p", meta.sin_casen.includes(p.cut) ? "Sin estimación: la encuesta Casen no se hace en esta comuna y no hay cómo comprobar el resultado." : p.col ? "Sin estimación, porque los datos del Censo describen en buena parte al recinto y no a los hogares." : "Sin estimación: faltan datos del Censo.", "ayuda"));
    return caja;
  }
  const tabla = crear("table"), th = crear("thead"), tb = crear("tbody"), enc = crear("tr"), max = Math.max(...d.slice(0, 7));
  enc.append(...["Grupo", "", "Aquí", "Comuna", "Región"].map((t) => crear("th", t)));
  th.append(enc);
  for (let i = 6; i >= 0; i--) {
    const tr = crear("tr"), celda = crear("td", null, "barra"), barra = crear("i"), com = c[`gse_${GRUPOS[i]}`];
    barra.style.cssText = `width:${(100 * d[i]) / max}%;background:var(--${COLORES_GSE[i]})`;
    celda.append(barra);
    tr.append(crear("th", GRUPOS[i]), celda, crear("td", `${nf1.format(d[i])} %`), crear("td", com == null ? "s/d" : `${nf1.format(com)} %`), crear("td", `${nf1.format(meta.grupos_region[i])} %`));
    tb.append(tr);
  }
  tabla.append(th, tb);
  caja.append(tabla, crear("p", `Con el margen de error, ABC1 estaría entre ${rango(d[7], d[8])}, y D y E, entre ${rango(d[9], d[10])}.`, "ayuda"));
  return caja;
}

function pintarFicha({ p, punto }) {
  const c = porCut.get(p.cut), quien = identificar(p);
  const ficha = $("#ficha");
  const cabeza = crear("div", null, "ficha-cabeza"), textos = crear("div");
  textos.append(
    crear("h2", quien.nombre),
    crear("p", quien.lugar),
  );
  const cerrar = crear("button", "Cerrar", "cerrar");
  cerrar.type = "button";
  cerrar.onclick = () => elegir(null);
  cabeza.append(textos, cerrar);
  const codigo = crear("p", "Código INE ", "codigo"), copiar = crear("button", "Copiar", "enlace");
  copiar.type = "button";
  copiar.onclick = async () => {
    try {
      await navigator.clipboard.writeText(p.id);
      copiar.textContent = "Copiado";
    } catch {
      copiar.textContent = "Selecciónalo para copiarlo";
    }
  };
  codigo.append(crear("b", p.id), " ", copiar);
  ficha.replaceChildren(cabeza, codigo);
  if (p.hog != null) ficha.append(crear("p", `${plural(p.hog, "hogar", "hogares")}${p.per == null ? "" : ` y ${plural(p.per, "persona", "personas")}`}`, "conteo"));

  if (p.hog == null) {
    ficha.append(crear("p", "No hay hogares registrados aquí. Puede ser un parque, comercio, industria o un terreno que no está en la base censal.", "aviso"));
  } else {
    if (p.col) ficha.append(crear("p", `Unas ${nf.format(p.col)} de estas personas no viven en hogares: están en un recinto colectivo, como una residencia, un cuartel o una cárcel, o en situación de calle.`, "aviso"));
    if (p.poc === 1) ficha.append(crear("p", "Tiene menos de 10 hogares: un solo hogar cambia mucho el resultado.", "aviso"));
    ficha.append(bloqueGse(p, c), crear("h3", "Datos del Censo"));
    const tabla = crear("table"), th = crear("thead"), tb = crear("tbody"), fila = crear("tr");
    fila.append(...["Indicador", "Aquí", "Comuna", "Región"].map((t) => crear("th", t)));
    th.append(fila);
    for (const k of OBSERVADAS) {
      const tr = crear("tr", null, k === capa ? "activa" : "");
      tr.append(crear("th", CAPAS[k].corto), ...[p[k], c[k], meta.capas[k].region].map((v) =>
        crear("td", v == null ? "s/d" : nf1.format(v) + (k === "esc" ? "" : " %"))));
      tb.append(tr);
    }
    tabla.append(th, tb);
    ficha.append(tabla);
  }
  const osm = crear("a", "Ver las calles en OpenStreetMap", "osm");
  osm.href = `https://www.openstreetmap.org/?mlat=${punto.lat.toFixed(5)}&mlon=${punto.lng.toFixed(5)}#map=17/${punto.lat.toFixed(5)}/${punto.lng.toFixed(5)}`;
  osm.target = "_blank";
  osm.rel = "noopener";
  ficha.append(osm);
}

function elegir(nueva) {
  elegida = nueva;
  const id = nueva ? nueva.p.id : "";
  for (const s of ["zonas", "manzanas"]) mapa.setFilter(`${s}-elegida`, ["==", ["get", "id"], id]);
  $("#panel").classList.toggle("con-ficha", !!nueva);
  if (nueva) {
    pintarFicha(nueva);
    if (matchMedia("(max-width: 760px)").matches) $("#ficha").scrollIntoView({ block: "start" });
  } else {
    $("#ficha").replaceChildren(crear("p", "Toca una zona o manzana para ver su índice, sus grupos socioeconómicos y compararla con su comuna.", "ayuda"));
  }
}

function irAComuna(cut) {
  const f = comunas.features.find((x) => x.properties.cut === cut);
  if (!f) return mapa.fitBounds(meta.limites, { padding: 20 });
  if (meta.vistas_islas[cut]) return mapa.fitBounds(meta.vistas_islas[cut], { padding: 30 });
  const b = new maplibregl.LngLatBounds();
  for (const [x, y] of f.geometry.coordinates.flat(f.geometry.type === "Polygon" ? 1 : 2)) b.extend([x, y]);
  mapa.fitBounds(b, { padding: 30 });
}

/* Busca una manzana, entidad, zona o aldea por su código y la deja elegida. */
let codigos;
async function buscarCodigo(texto) {
  const id = texto.replace(/[\s.·-]/g, "").replace(/^0+(?=\d)/, "");
  if (!/^\d+$/.test(id)) throw new Error("Escribe solo los números del código.");
  // Aldea, zona o manzana: 6, 9 o 13 dígitos si la comuna usa 4, y uno más si usa 5.
  const largo = [6, 9, 13].includes(id.length) ? 4 : 5, comuna = Number(id.slice(0, largo));
  if (!porCut.has(comuna)) {
    const otra = regiones.find((r) => r.region === Math.floor(comuna / 1000));
    if (otra && otra.region !== meta.region) return irARegion(otra.region, id);
    throw new Error(`Los primeros ${largo} dígitos no corresponden a una comuna de las regiones disponibles.`);
  }
  codigos ??= fetch(`${datos}/codigos.json`).then((r) => (r.ok ? r.json() : Promise.reject()));
  let todos;
  try {
    todos = await codigos;
  } catch {
    codigos = undefined;
    throw new Error("No se pudo cargar el buscador. Intenta de nuevo.");
  }
  const lugar = todos[comuna]?.[id.slice(largo)];
  if (!lugar) throw new Error("No encontré ese código. El de una manzana o entidad rural tiene 14 dígitos y el de una zona, 10 (uno menos en las regiones 1 a 9).");
  const [lng, lat, zoom] = lugar, capaMapa = zoom >= meta.zoom_manzanas ? "manzanas" : "zonas";
  mapa.jumpTo({ center: [lng, lat], zoom });
  await new Promise((ok) => mapa.once("idle", ok));
  const f = mapa.querySourceFeatures(capaMapa, { sourceLayer: capaMapa, filter: ["==", ["get", "id"], id] })[0];
  if (!f) throw new Error("Encontré el lugar, pero no cargaron sus datos. Intenta de nuevo.");
  elegir({ p: f.properties, punto: { lng, lat } });
  $("#ficha").scrollIntoView({ block: "start" });
}

function armarBuscador() {
  const error = $("#codigo-error"), boton = $("#buscar button");
  $("#codigo").oninput = () => { error.textContent = ""; };
  $("#buscar").onsubmit = async (e) => {
    e.preventDefault();
    error.textContent = "";
    if (!$("#codigo").value.trim()) { error.textContent = "Escribe un código."; return; }
    boton.disabled = true;
    try {
      await buscarCodigo($("#codigo").value);
    } catch (x) {
      error.textContent = x.message;
    } finally {
      boton.disabled = false;
    }
  };
}

function armarTabla() {
  const cols = ["comuna", "hog", ...Object.keys(CAPAS).filter((k) => !CAPAS[k].categoria)];
  const nombres = { comuna: "Comuna", hog: "Hogares", ...Object.fromEntries(Object.entries(CAPAS).map(([k, c]) => [k, k === "esc" ? "Escolaridad (años)" : k === "nse" ? "Índice NSE" : k === "abc" ? "ABC1 (%)" : k === "de" ? "D y E (%)" : `${c.corto} (%)`])) };
  let orden = "comuna", desc = false;
  const cuerpo = $("#tabla tbody"), cabeza = crear("tr");
  const fila = (d, total) => {
    const tr = crear("tr", null, total ? "total" : "");
    const th = crear("th");
    th.scope = "row";
    if (total) th.textContent = d.comuna;
    else {
      const b = crear("button", d.comuna, "enlace");
      b.type = "button";
      b.onclick = () => { $("#tabla").close(); $("#comuna").value = d.cut; irAComuna(d.cut); };
      b.style.cssText = "min-height:0;border:0;padding:0;background:none";
      th.append(b);
    }
    tr.append(th, ...cols.slice(1).map((k) => crear("td", d[k] == null ? "s/d" : k === "hog" ? nf.format(d[k]) : nf1.format(d[k]))));
    return tr;
  };
  const pintar = () => {
    const filas = [...porCut.values()].sort((a, b) =>
      (a[orden] == null) - (b[orden] == null) || (orden === "comuna" ? a.comuna.localeCompare(b.comuna, "es") : a[orden] - b[orden]) * (desc ? -1 : 1));
    const region = { comuna: meta.nombre, hog: meta.hogares_region };
    for (const k of cols.slice(2)) region[k] = meta.capas[k].region;
    cuerpo.replaceChildren(fila(region, true), ...filas.map((d) => fila(d)));
    [...cabeza.children].forEach((th, i) => {
      const activa = cols[i] === orden;
      if (activa) th.setAttribute("aria-sort", desc ? "descending" : "ascending");
      else th.removeAttribute("aria-sort");
      th.firstChild.textContent = nombres[cols[i]] + (activa ? (desc ? " ↓" : " ↑") : "");
    });
  };
  for (const k of cols) {
    const th = crear("th"), b = crear("button");
    th.scope = "col";
    b.type = "button";
    b.onclick = () => { desc = orden === k ? !desc : k !== "comuna"; orden = k; pintar(); };
    th.append(b);
    cabeza.append(th);
  }
  $("#tabla thead").append(cabeza);
  pintar();
  $("#ver-tabla").onclick = () => $("#tabla").showModal();
}

function armarCalles() {
  mapa.addSource("calles", { type: "vector", url: CALLES.url });
  for (const { id, desde, tam, clases } of CALLES.niveles) {
    mapa.addLayer({
      id, type: "symbol", source: "calles", "source-layer": "transportation_name", minzoom: desde,
      filter: ["in", ["get", "class"], ["literal", clases]],
      layout: {
        "symbol-placement": "line", "symbol-spacing": 320, "text-field": ["get", "name"],
        "text-font": ["Noto Sans Regular"], "text-size": ["interpolate", ["linear"], ["zoom"], desde, tam, 17, tam + 3],
      },
      paint: { "text-color": tono("tinta"), "text-halo-color": tono("halo"), "text-halo-width": 1.6 },
    });
  }
  mapa.on("sourcedata", (e) => {
    if (e.sourceId === "calles" && e.tile) $("#calles-estado").textContent = "";
  });
  $("#con-calles").onchange = (e) => {
    for (const { id } of CALLES.niveles) mapa.setLayoutProperty(id, "visibility", e.target.checked ? "visible" : "none");
  };
}
const esDeCalles = (e) => e.sourceId === "calles" || /openfreemap/.test(`${e.error?.url} ${e.error?.message}`);

/* Nombres de comunas en HTML: se ocultan los que chocan, partiendo por las más pobladas. */
function armarEtiquetas() {
  const lista = [...porCut.values()].sort((a, b) => b.per - a.per).map((c) => {
    const el = crear("div", null, "etiqueta"), texto = crear("span", c.comuna);
    el.append(texto);
    new maplibregl.Marker({ element: el }).setLngLat([c.lon, c.lat]).addTo(mapa);
    return { el, texto, c };
  });
  const acomodar = () => {
    const puestas = [];
    for (const { el, texto, c } of lista) {
      const { x, y } = mapa.project([c.lon, c.lat]);
      const w = texto.offsetWidth / 2 + 5, h = 10;
      const choca = mapa.getZoom() >= 13.5 || puestas.some((p) => Math.abs(p.x - x) < p.w + w && Math.abs(p.y - y) < 2 * h);
      el.classList.toggle("oculta", choca);
      if (!choca) puestas.push({ x, y, w });
    }
  };
  mapa.on("move", acomodar);
  mapa.on("resize", acomodar);
  document.fonts.ready.then(acomodar);
  acomodar();
}

/* Textos que dependen de la región. */
function escribirTextos() {
  document.title = `Mapa socioeconómico abierto: ${meta.nombre}`;
  $("#mapa").setAttribute("aria-label", `Mapa de la ${meta.nombre}`);
  $("#titulo-region").textContent = `${meta.nombre}, Censo y Casen 2024`;
  $("#codigo").placeholder = meta.region === 13 ? "13118041004034" : `Ej.: ${[...porCut.keys()].sort()[0]}…`;
  if (meta.colaboracion) {
    const a = crear("a", meta.colaboracion.nombre);
    a.href = meta.colaboracion.url;
    a.target = "_blank";
    a.rel = "noopener";
    $("#colaboracion").append(`${meta.nombre.replace("Región de ", "")}, con la colaboración de `, a);
    $("#colaboracion").hidden = false;
  }
  const n = meta.comunas_comparadas, s = meta.sin_ver_la_region;
  const sinCasen = meta.sin_casen.length ? ` En ${meta.sin_casen.map((c) => porCut.get(c).comuna).join(" y ")} no hay encuesta Casen, así que no se estima.` : "";
  const errores = `${nf1.format(meta.errores.nse)} puntos en el índice, ${nf1.format(meta.errores.abc)} en ABC1 y ${nf1.format(meta.errores.de)} en D y E`;
  $("#validacion").textContent = n >= 5
    ? `El total regional se ajusta a Casen. En las ${n} comunas con más muestra, y sin usar sus propios datos, el error medio fue de ${errores}. En las otras ${porCut.size - n - meta.sin_casen.length}, Casen encuestó menos de 200 hogares y la estimación casi no se puede comprobar comuna por comuna.${sinCasen}`
    : `El total regional se ajusta a Casen. Aquí solo ${n} comunas tienen muestra suficiente para comparar, así que la prueba comunal dice poco. En otra prueba, el modelo no vio ningún hogar de la región ni se ajustó a su total: estimó ${nf1.format(s.nse.modelo)} puntos en el índice, contra ${nf1.format(s.nse.casen)} en Casen; ${nf1.format(s.abc1.modelo)} % de ABC1, contra ${nf1.format(s.abc1.casen)} % en Casen, y ${nf1.format(s.de.modelo)} % de D y E, contra ${nf1.format(s.de.casen)} %. En las comunas chicas, la estimación casi no se puede comprobar.${sinCasen}`;
  $("#mar-min").textContent = meta.margenes_nse["100+"];
  $("#mar-max").textContent = meta.margenes_nse["1-9"];
  $("#mediana").textContent = meta.mediana_hogares;
  $("#sin-manzana").textContent = nf1.format(meta.pct_sin_manzana);
}

/* --- Tema claro u oscuro --- */
function repintar() {
  const poner = (id, propiedad, nombre) => mapa.getLayer(id) && mapa.setPaintProperty(id, propiedad, tono(nombre));
  poner("fondo", "background-color", "fondo-mapa");
  poner("comunas-fondo", "fill-color", "sin");
  poner("comunas", "line-color", "tinta");
  poner("zonas-borde", "line-color", "borde-zona");
  poner("manzanas-borde", "line-color", "borde-manzana");
  for (const s of ["zonas", "manzanas"]) {
    mapa.setPaintProperty(s, "fill-color", colorDe(capa));
    poner(`${s}-elegida`, "line-color", "elegida");
  }
  for (const { id } of CALLES.niveles) {
    poner(id, "text-color", "tinta");
    poner(id, "text-halo-color", "halo");
  }
}
const oscuro = () => raiz.dataset.tema === "oscuro";
function ponerTema(tema) {
  raiz.dataset.tema = tema;
  $("#tema").textContent = oscuro() ? "Tema claro" : "Tema oscuro";
  if (mapa?.getLayer("manzanas")) repintar();
}
function armarTema() {
  const guardado = () => { try { return localStorage.getItem("socioeconomico-tema"); } catch { return null; } };
  ponerTema(raiz.dataset.tema);
  $("#tema").onclick = () => {
    ponerTema(oscuro() ? "claro" : "oscuro");
    try { localStorage.setItem("socioeconomico-tema", raiz.dataset.tema); } catch { /* sin almacenamiento, dura lo que la visita */ }
  };
  // Mientras la persona no elija, sigue al equipo.
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", (e) => { if (!guardado()) ponerTema(e.matches ? "oscuro" : "claro"); });
}

async function iniciar() {
  armarTema();
  const json = (u) => fetch(u).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${u}: ${r.status}`))));
  avisar("Cargando el mapa");
  const protocolo = new pmtiles.Protocol();
  maplibregl.addProtocol("pmtiles", protocolo.tile);
  let zonas, manzanas;
  regiones = await json("datos/regiones.json");
  const region = (regiones.find((r) => r.region === Number(params.get("region"))) ?? regiones.find((r) => r.region === 13)).region;
  datos = carpeta(region);
  [meta, comunas, zonas, manzanas] = await Promise.all([
    json(`${datos}/capas.json`), json(`${datos}/comunas.geojson`),
    abrirTeselas(protocolo, "zonas"), abrirTeselas(protocolo, "manzanas"),
  ]);
  porCut = new Map(comunas.features.map((f) => [f.properties.cut, f.properties]));

  for (const [k, c] of Object.entries(CAPAS)) {
    const label = crear("label"), input = crear("input");
    Object.assign(input, { type: "radio", name: "capa", value: k, checked: k === capa });
    input.onchange = () => { cambiarCapa(k); label.scrollIntoView({ block: "nearest", inline: "center" }); };
    label.append(input, c.corto);
    $(c.estimada ? "#capas-estimadas" : "#capas-observadas").append(label);
  }
  for (const c of [...porCut.values()].sort((a, b) => a.comuna.localeCompare(b.comuna, "es"))) $("#comuna").append(new Option(c.comuna, c.cut));
  $("#comuna").onchange = (e) => irAComuna(Number(e.target.value));
  $("#region").append(...regiones.map((r) => new Option(r.nombre, r.region, false, r.region === region)));
  $("#region").onchange = (e) => irARegion(e.target.value);
  escribirTextos();
  $("#ver-acerca").onclick = () => $("#acerca").showModal();
  pintarLeyenda();
  armarTabla();

  const relleno = (s) => ({ id: s, type: "fill", source: s, "source-layer": s, paint: { "fill-color": colorDe(capa), "fill-opacity": OPACIDAD, "fill-antialias": false } });
  const borde = (s, sufijo, paint, extra = {}) => ({ id: `${s}-${sufijo}`, type: "line", source: s, "source-layer": s, paint, ...extra });
  const marca = { "line-color": tono("elegida"), "line-width": 2.5 };
  // Una región muy alta necesita más espacio a los lados para verse entera.
  const holgura = meta.zoom_minimo < 7 ? [9, 3] : [1.5, 1];
  mapa = new maplibregl.Map({
    container: "mapa",
    hash: "m",
    bounds: meta.vista,
    minZoom: meta.zoom_minimo, maxZoom: 18,
    maxBounds: [[meta.limites_con_islas[0][0] - holgura[0], meta.limites_con_islas[0][1] - holgura[1]], [meta.limites_con_islas[1][0] + holgura[0], meta.limites_con_islas[1][1] + holgura[1]]],
    dragRotate: false, pitchWithRotate: false, touchPitch: false,
    attributionControl: false,
    style: {
      version: 8,
      glyphs: CALLES.letras,
      sources: {
        zonas: { type: "vector", url: zonas },
        manzanas: { type: "vector", url: manzanas },
        comunas: { type: "geojson", data: comunas },
      },
      layers: [
        { id: "fondo", type: "background", paint: { "background-color": tono("fondo-mapa") } },
        // Lo que el INE no asigna a ninguna entidad se ve como "Sin dato".
        { id: "comunas-fondo", type: "fill", source: "comunas", maxzoom: meta.zoom_manzanas, paint: { "fill-color": tono("sin"), "fill-antialias": false } },
        { ...relleno("zonas"), maxzoom: meta.zoom_manzanas },
        borde("zonas", "borde", { "line-color": tono("borde-zona"), "line-width": 0.4, "line-opacity": 0.6 }, { maxzoom: meta.zoom_manzanas }),
        { ...relleno("manzanas"), minzoom: meta.zoom_manzanas },
        borde("manzanas", "borde", { "line-color": tono("borde-manzana"), "line-width": 0.5, "line-opacity": ["interpolate", ["linear"], ["zoom"], 13, 0, 15, 0.8] }, { minzoom: 13 }),
        { id: "comunas", type: "line", source: "comunas", paint: { "line-color": tono("tinta"), "line-width": ["interpolate", ["linear"], ["zoom"], 8, 0.7, 13, 2], "line-opacity": 0.75 } },
        borde("zonas", "elegida", marca, { maxzoom: meta.zoom_manzanas, filter: ["==", ["get", "id"], ""] }),
        borde("manzanas", "elegida", marca, { minzoom: meta.zoom_manzanas, filter: ["==", ["get", "id"], ""] }),
      ],
    },
    locale: { "NavigationControl.ZoomIn": "Acercar", "NavigationControl.ZoomOut": "Alejar", "Map.Title": "Mapa", "AttributionControl.ToggleAttribution": "Mostrar fuentes" },
  });
  mapa.touchZoomRotate.disableRotation();
  mapa.keyboard.disableRotation();
  mapa.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  mapa.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
  mapa.addControl(new maplibregl.AttributionControl({ compact: false, customAttribution: "Fuente: INE, Censo 2024; MDSF, Casen 2024; matriz GSE AIM 2023. Procesamiento propio (CC BY-SA 4.0)" }), "bottom-right");
  window.mapaML = mapa; // para inspeccionarlo desde la consola

  const rotulo = () => avisar(mapa.getZoom() >= meta.zoom_manzanas ? "Manzanas" : "Zonas censales. Acércate para ver manzanas");
  mapa.on("error", (e) => {
    console.error(e.error);
    if (esDeCalles(e)) {
      $("#calles-estado").textContent = "No disponibles por ahora";
      return;
    }
    avisar("No se pudo cargar una parte del mapa. Recarga la página", true);
  });
  await new Promise((ok) => mapa.once("load", ok));
  repintar(); // por si el tema cambió mientras cargaba
  rotulo();
  mapa.on("zoomend", rotulo);
  armarCalles();
  armarEtiquetas();
  armarBuscador();
  if (params.get("codigo")) {
    $("#codigo").value = params.get("codigo");
    const u = new URL(location.href);
    u.searchParams.delete("codigo");
    history.replaceState(history.state, "", u);
    $("#buscar").requestSubmit();
  }

  const globo = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10 });
  const activas = () => [mapa.getZoom() >= meta.zoom_manzanas ? "manzanas" : "zonas"];
  if (matchMedia("(hover: hover)").matches) {
    mapa.on("mousemove", (e) => {
      const f = mapa.queryRenderedFeatures(e.point, { layers: activas() })[0];
      mapa.getCanvas().style.cursor = f ? "pointer" : "";
      if (!f) { sobre = null; return globo.remove(); }
      const p = f.properties, clave = p.id + capa;
      globo.setLngLat(e.lngLat);
      if (sobre !== clave) {
        sobre = clave;
        const caja = crear("div");
        const d = CAPAS[capa].estimada && leerGse(p), i = { abc: 7, de: 9, nse: 11 }[capa];
        if (CAPAS[capa].categoria) caja.append(crear("b", d ? `${GRUPOS[p.top]}, con ${nf.format(Math.round(d[p.top]))} % de los hogares` : "Sin dato"));
        else caja.append(crear("b", valor(p[capa], capa)));
        if (d && !CAPAS[capa].categoria) caja.append(crear("div", `Margen: entre ${capa === "nse" ? `${Math.round(d[i])} y ${Math.round(d[i + 1])}` : rango(d[i], d[i + 1])}`));
        caja.append(crear("div", `${identificar(p).nombre}, ${porCut.get(p.cut).comuna}`));
        globo.setDOMContent(caja).addTo(mapa);
      }
    });
    mapa.on("mouseout", () => { sobre = null; globo.remove(); });
  }
  mapa.on("click", (e) => {
    const f = mapa.queryRenderedFeatures(e.point, { layers: activas() })[0];
    elegir(f ? { p: f.properties, punto: e.lngLat } : null);
  });
}

iniciar().catch((e) => {
  console.error(e);
  avisar("No se pudo cargar el mapa. Recarga la página", true);
});
