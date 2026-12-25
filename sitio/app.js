import * as maplibregl from "./vendor/maplibre-gl.mjs";

const CAPAS = {
  esc: { corto: "Escolaridad", titulo: "Años de escolaridad promedio", nota: "Personas de 18 años o más", unidad: " años" },
  ter: { corto: "Educación terciaria", titulo: "Con educación terciaria", nota: "Técnica superior, universitaria o postgrado, sobre personas de 18 años o más", unidad: " %" },
  pro: { corto: "Directivos y profesionales", titulo: "Directivos y profesionales", nota: "Sobre ocupados con ocupación declarada", unidad: " %" },
  int: { corto: "Internet fija", titulo: "Hogares con internet fija", nota: "Sobre el total de hogares", unidad: " %" },
  hac: { corto: "Hacinamiento", titulo: "Viviendas hacinadas", nota: "Sobre viviendas ocupadas con moradores presentes", unidad: " %" },
  arr: { corto: "Arriendo", titulo: "Hogares que arriendan", nota: "Con o sin contrato, sobre el total de hogares", unidad: " %" },
};
const COLORES = ["#f4dacd", "#e6b9b4", "#d18f97", "#b3627c", "#8a3a60", "#561c45"];
const TIPOS = { zona: "Zona censal", aldea: "Aldea", entidad_rural: "Entidad rural", manzana: "Manzana" };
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
const RM = [[-71.72, -34.3], [-69.76, -32.92]];
const URBANO = [[-70.86, -33.66], [-70.48, -33.32]];

const $ = (s) => document.querySelector(s);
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

const pedida = new URLSearchParams(location.search).get("capa");
let capa = pedida in CAPAS ? pedida : "esc";
let meta, comunas, porCut, mapa, elegida = null, sobre = null;

/* Lee trozos del archivo si el servidor lo permite; si no (por ejemplo,
   python -m http.server), lo baja completo una sola vez. */
async function abrirTeselas(protocolo, nombre) {
  const url = new URL(`datos/${nombre}.pmtiles`, document.baseURI).href;
  const control = new AbortController();
  const r = await fetch(url, { headers: { Range: "bytes=0-0" }, signal: control.signal });
  if (!r.ok) throw new Error(`${nombre}: ${r.status}`);
  if (r.status === 206) {
    control.abort();
    return `pmtiles://${url}`;
  }
  protocolo.add(new pmtiles.PMTiles(new pmtiles.FileSource(new File([await r.blob()], nombre))));
  return `pmtiles://${nombre}`;
}

const colorDe = (k) => [
  "case", ["==", ["typeof", ["get", k]], "number"],
  ["step", ["get", k], COLORES[0], ...meta.capas[k].cortes.flatMap((c, i) => [c, COLORES[i + 1]])],
  "#ffffff",
];
const OPACIDAD = ["case", ["==", ["get", "poc"], 1], 0.4, 1];

function pintarLeyenda() {
  const { titulo, nota } = CAPAS[capa];
  const { cortes, region } = meta.capas[capa];
  $("#ley-titulo").textContent = titulo;
  $("#ley-nota").textContent = `${nota}. Región: ${valor(region, capa)}`;
  const f = (n) => new Intl.NumberFormat("es-CL").format(n);
  $("#ley-colores").replaceChildren(...COLORES.map((color, i) => {
    const li = crear("li"), muestra = crear("i");
    muestra.style.background = color;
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

function pintarFicha({ p, punto }) {
  const c = porCut.get(p.cut);
  const ficha = $("#ficha");
  const cabeza = crear("div", null, "ficha-cabeza"), textos = crear("div");
  textos.append(
    crear("h2", c.comuna),
    crear("p", `${TIPOS[p.t]}${p.hog == null ? "" : `, ${plural(p.hog, "hogar", "hogares")}`}${p.per == null ? "" : ` y ${plural(p.per, "persona", "personas")}`}`),
  );
  const cerrar = crear("button", "Cerrar", "cerrar");
  cerrar.type = "button";
  cerrar.onclick = () => elegir(null);
  cabeza.append(textos, cerrar);
  ficha.replaceChildren(cabeza);

  if (p.hog == null) {
    ficha.append(crear("p", "No hay hogares registrados aquí. Puede ser un parque, comercio, industria o un terreno que no está en la base censal.", "aviso"));
  } else {
    if (p.poc === 1) ficha.append(crear("p", "Tiene menos de 10 hogares: un solo hogar cambia mucho los porcentajes.", "aviso"));
    const tabla = crear("table"), th = crear("thead"), tb = crear("tbody"), fila = crear("tr");
    fila.append(...["Indicador", "Aquí", "Comuna", "Región"].map((t) => crear("th", t)));
    th.append(fila);
    for (const k of Object.keys(CAPAS)) {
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
    $("#ficha").replaceChildren(crear("p", "Toca una zona o manzana para comparar sus datos con los de su comuna.", "ayuda"));
  }
}

function irAComuna(cut) {
  const f = comunas.features.find((x) => x.properties.cut === cut);
  if (!f) return mapa.fitBounds(RM, { padding: 20 });
  const b = new maplibregl.LngLatBounds();
  for (const [x, y] of f.geometry.coordinates.flat(f.geometry.type === "Polygon" ? 1 : 2)) b.extend([x, y]);
  mapa.fitBounds(b, { padding: 30 });
}

function armarTabla() {
  const cols = ["comuna", "hog", ...Object.keys(CAPAS)];
  const nombres = { comuna: "Comuna", hog: "Hogares", ...Object.fromEntries(Object.entries(CAPAS).map(([k, c]) => [k, k === "esc" ? "Escolaridad (años)" : `${c.corto} (%)`])) };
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
    tr.append(th, ...cols.slice(1).map((k) => crear("td", k === "hog" ? nf.format(d[k]) : nf1.format(d[k]))));
    return tr;
  };
  const pintar = () => {
    const filas = [...porCut.values()].sort((a, b) =>
      (orden === "comuna" ? a.comuna.localeCompare(b.comuna, "es") : a[orden] - b[orden]) * (desc ? -1 : 1));
    const region = { comuna: "Región Metropolitana", hog: meta.hogares_region };
    for (const k of Object.keys(CAPAS)) region[k] = meta.capas[k].region;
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
      paint: { "text-color": "#26231d", "text-halo-color": "#ffffff", "text-halo-width": 1.6 },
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

async function iniciar() {
  const json = (u) => fetch(u).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${u}: ${r.status}`))));
  avisar("Cargando el mapa");
  const protocolo = new pmtiles.Protocol();
  maplibregl.addProtocol("pmtiles", protocolo.tile);
  let zonas, manzanas;
  [meta, comunas, zonas, manzanas] = await Promise.all([
    json("datos/capas.json"), json("datos/comunas.geojson"),
    abrirTeselas(protocolo, "zonas"), abrirTeselas(protocolo, "manzanas"),
  ]);
  porCut = new Map(comunas.features.map((f) => [f.properties.cut, f.properties]));

  for (const [k, c] of Object.entries(CAPAS)) {
    const label = crear("label"), input = crear("input");
    Object.assign(input, { type: "radio", name: "capa", value: k, checked: k === capa });
    input.onchange = () => { cambiarCapa(k); label.scrollIntoView({ block: "nearest", inline: "center" }); };
    label.append(input, c.corto);
    $("#capas").append(label);
  }
  for (const c of [...porCut.values()].sort((a, b) => a.comuna.localeCompare(b.comuna, "es"))) $("#comuna").append(new Option(c.comuna, c.cut));
  $("#comuna").onchange = (e) => irAComuna(Number(e.target.value));
  $("#ver-acerca").onclick = () => $("#acerca").showModal();
  pintarLeyenda();
  armarTabla();

  const relleno = (s) => ({ id: s, type: "fill", source: s, "source-layer": s, paint: { "fill-color": colorDe(capa), "fill-opacity": OPACIDAD, "fill-antialias": false } });
  const borde = (s, sufijo, paint, extra = {}) => ({ id: `${s}-${sufijo}`, type: "line", source: s, "source-layer": s, paint, ...extra });
  const marca = { "line-color": "#111111", "line-width": 2.5 };
  mapa = new maplibregl.Map({
    container: "mapa",
    hash: "m",
    bounds: URBANO,
    minZoom: 7, maxZoom: 18,
    maxBounds: [[-73.2, -35.3], [-68.2, -32]],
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
        { id: "fondo", type: "background", paint: { "background-color": "#e4e8e6" } },
        { ...relleno("zonas"), maxzoom: meta.zoom_manzanas },
        borde("zonas", "borde", { "line-color": "#ffffff", "line-width": 0.4, "line-opacity": 0.6 }, { maxzoom: meta.zoom_manzanas }),
        { ...relleno("manzanas"), minzoom: meta.zoom_manzanas },
        borde("manzanas", "borde", { "line-color": "#aaa493", "line-width": 0.5, "line-opacity": ["interpolate", ["linear"], ["zoom"], 13, 0, 15, 0.8] }, { minzoom: 13 }),
        { id: "comunas", type: "line", source: "comunas", paint: { "line-color": "#26231d", "line-width": ["interpolate", ["linear"], ["zoom"], 8, 0.7, 13, 2], "line-opacity": 0.75 } },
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
  mapa.addControl(new maplibregl.AttributionControl({ compact: false, customAttribution: "Fuente: INE, Censo 2024 (CC BY-SA 4.0). Procesamiento propio" }), "bottom-right");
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
  rotulo();
  mapa.on("zoomend", rotulo);
  armarCalles();
  armarEtiquetas();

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
        caja.append(crear("b", valor(p[capa], capa)), crear("div", `${porCut.get(p.cut).comuna}, ${TIPOS[p.t].toLowerCase()}`));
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
