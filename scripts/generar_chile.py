#!/usr/bin/env python3
"""Genera la portada del sitio: Chile por comuna, en tres franjas lado a lado.

Uso (después de generar todas las regiones):
    python3 scripts/generar_chile.py

Chile es unas diez veces más largo que ancho. Para que se vean las comunas, se corta en
norte, centro y sur, y cada franja se dibuja a su propia escala. Las coordenadas de este
archivo son solo para esa portada: no sirven para medir ni ubicar lugares.

Escribe en sitio/datos/chile: comunas.geojson, regiones.geojson y capas.json.
"""
from __future__ import annotations

import json
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.affinity import affine_transform

import estimar_gse as e
import generar_mapa as g
import limpiar_censo as l

SALIDA = g.SITIO / "chile"
# Regiones de cada franja, tolerancia para simplificar (m) e islas que se omiten (km²).
FRANJAS = {
    "Norte": ([15, 1, 2, 3, 4], 1100, 8),
    "Centro": ([5, 13, 6, 7, 16, 8, 9], 500, 4),
    "Sur": ([14, 10, 11, 12], 1900, 25),
}
ALTO = 2_000_000  # alto de cada franja en el lienzo, en metros de Web Mercator
ESPACIO = 130_000


def leer_comunas(region: int) -> gpd.GeoDataFrame:
    c = gpd.read_file(g.SITIO / f"r{region:02d}" / "comunas.geojson")
    lejanas = l.regiones()[str(region)].get("islas_lejanas", [])
    return c[~c["cut"].isin(lejanas)].assign(region=region)


def armar_franjas() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, list[dict]]:
    comunas, bordes, rotulos, x = [], [], [], 0.0
    for nombre, (regiones, tolerancia, islote) in FRANJAS.items():
        c = pd.concat([leer_comunas(r) for r in regiones], ignore_index=True).to_crs(l.CRS_METROS)
        # Cada región se simplificó por separado: se vuelven a calzar sus límites comunes.
        c["geometry"] = shapely.coverage_simplify(shapely.set_precision(c.geometry.values, 1), tolerancia)
        partes = c.explode(index_parts=False)
        mayor = partes.area.groupby(partes["cut"]).transform("max")
        partes = partes[(partes.area > islote * 1e6) | (partes.area == mayor)]
        c = partes.dissolve("cut").reset_index()
        r = c[["region", "geometry"]].dissolve("region").reset_index()
        c, r = c.to_crs(3857), r.to_crs(3857)
        x0, y0, x1, y1 = c.total_bounds
        k = ALTO / (y1 - y0)
        matriz = [k, 0, 0, k, x - k * x0, -ALTO / 2 - k * y0]
        for capa, destino in ((c, comunas), (r, bordes)):
            capa["geometry"] = [affine_transform(forma, matriz) for forma in capa.geometry]
            destino.append(capa)
        ancho = k * (x1 - x0)
        rotulos.append({"nombre": nombre, "x": x + ancho / 2})
        x += ancho + ESPACIO
    comunas, bordes = (gpd.GeoDataFrame(pd.concat(p, ignore_index=True), crs=3857) for p in (comunas, bordes))
    centros = comunas.geometry.representative_point().to_crs(4326)
    comunas["lon"], comunas["lat"] = centros.x.round(4), centros.y.round(4)
    puntas = gpd.GeoSeries(gpd.points_from_xy([r["x"] for r in rotulos], [ALTO / 2] * 3), crs=3857).to_crs(4326)
    rotulos = [{"nombre": r["nombre"], "lon": round(p.x, 4), "lat": round(p.y, 4)}
               for r, p in zip(rotulos, puntas)]
    return comunas.to_crs(4326), bordes.to_crs(4326), rotulos


def promedios_censo() -> tuple[pd.Series, dict]:
    """Indicadores del país, con las mismas fórmulas que las comunas, y su cobertura."""
    tablas, hogares, en_mapa = [], [], 0.0
    for r in map(int, l.regiones()):
        l.REGION = r
        tablas.append(l.leer_tabla())
        control = json.loads(l.procesado("control.json").read_text(encoding="utf-8"))["n_per"]
        en_mapa += control["en_mapa"]
        u = pd.read_parquet(l.procesado("unidades.parquet"), columns=["n_hog"])["n_hog"]
        hogares.append(u[u.fillna(0) > 0])
    l.REGION = 0
    pais = l.resumir_comunas(pd.concat(tablas, ignore_index=True)).loc[0]
    return pais, {"mediana_hogares": int(pd.concat(hogares).median()),
                  "pct_sin_manzana": round(100 - 100 * en_mapa / float(pais["n_per"]), 1)}


def main() -> int:
    faltan = [r for r in l.regiones() if not (g.SITIO / f"r{int(r):02d}" / "capas.json").exists()]
    if faltan:
        print(f"ERROR: genera antes las regiones {', '.join(faltan)}", file=sys.stderr)
        return 1
    SALIDA.mkdir(parents=True, exist_ok=True)
    # Primero Casen: leerla ocupa unos 6 GB, así que conviene hacerlo con la memoria libre.
    p = e.leer_casen()[1].groupby("gse")["expr"].sum().reindex(range(7)).to_numpy()
    p = (p / p.sum())[None]
    comunas, bordes, rotulos = armar_franjas()
    grupos = comunas[[f"gse_{x}" for x in e.GRUPOS]]
    comunas["top"] = grupos.fillna(-1).to_numpy().argmax(1)
    comunas["top"] = comunas["top"].where(grupos.notna().all(axis=1)).astype("Int32")
    for tabla, nombre in ((comunas, "comunas"), (bordes, "regiones")):
        ruta = SALIDA / f"{nombre}.geojson"
        ruta.unlink(missing_ok=True)
        tabla.to_file(ruta, driver="GeoJSON", COORDINATE_PRECISION=3)

    pais, cobertura = promedios_censo()
    casen = {"nse": e.puntos(p, "nse")[0], "abc": e.puntos(p, "abc1")[0], "de": e.puntos(p, "de")[0]}
    referencia = json.loads(g.REFERENCIA.read_text(encoding="utf-8"))["capas"]
    capas = {k: {"cortes": referencia[k]["cortes"], "region": round(float(v), 1)} for k, v in casen.items()}
    capas |= {k: {"cortes": referencia[k]["cortes"], "region": round(float(pais[col]), 1)}
              for k, (col, _) in g.CAPAS.items()}
    val = [json.loads((l.RAIZ / "modelo" / f"validacion_r{int(r):02d}.json").read_text(encoding="utf-8"))
           for r in l.regiones()]
    n = np.array([v["comunas_comparadas"] for v in val])
    margen = [v["margen_nse_por_hogares"] for v in val]
    x0, y0, x1, y1 = (round(float(v), 2) for v in comunas.total_bounds)
    meta = {
        "nombre": "Chile", "limites": [[x0, y0], [x1, y1]], "franjas": rotulos,
        "hogares_region": int(pais["n_hog"]), "nse_pais": capas["nse"]["region"], "capas": capas,
        "grupos_region": (100 * p[0]).round(1).tolist(), **cobertura,
        "comunas": len(comunas), "comunas_comparadas": int(n.sum()),
        "errores": {k: round(float(sum(v[c]["error_medio"] * m for v, m in zip(val, n)) / n.sum()), 1)
                    for k, c in (("nse", "nse"), ("abc", "abc1"), ("de", "de"))},
        "margenes_nse": {k: int(round(np.median([m[k] for m in margen]))) for k in margen[0]},
        "sin_casen": sorted(c for d in l.regiones().values() for c in d.get("sin_casen", [])),
    }
    (SALIDA / "capas.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for ruta in sorted(SALIDA.iterdir()):
        print(f"{ruta.name:20} {ruta.stat().st_size / 1e6:6.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
