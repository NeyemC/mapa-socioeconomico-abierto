#!/usr/bin/env python3
"""Convierte los datos limpios en los archivos que usa el sitio (carpeta sitio/datos).

Uso:
    python3 scripts/generar_mapa.py

Escribe:
    zonas.pmtiles      vista lejana: zonas censales, aldeas y entidades rurales
    manzanas.pmtiles   vista cercana: manzanas y entidades rurales
    comunas.geojson    límites y promedios comunales
    capas.json         cortes de color y promedio regional
    codigos.json       ubicación de cada código INE, para el buscador
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely

RAIZ = Path(__file__).resolve().parent.parent
LIMPIOS = RAIZ / "data" / "processed"
CRUDOS = RAIZ / "data" / "raw" / "censo"
SALIDA = RAIZ / "sitio" / "datos"
ZOOM_MANZANAS = 12
ZOOM_MAXIMO = 13  # más cerca se amplía la misma tesela, con precisión de cerca de 1 m
CLASES = 6

# nombre corto en las teselas: (columna, redondeo de los cortes)
CAPAS = {
    "esc": ("escolaridad_18", 0.5),
    "ter": ("pct_terciaria", 5),
    "pro": ("pct_directivos_profesionales", 5),
    "int": ("pct_internet_fija", 5),
    "hac": ("pct_hacinamiento", 1),
    "arr": ("pct_arriendo", 5),
}
# Capas estimadas (ver estimar_gse.py).
ESTIMADAS = {"abc": ("abc1", 5), "de": ("de", 5)}
GRUPOS = ["E", "D", "C3", "C2", "C1b", "C1a", "AB"]


def cuantil_ponderado(valores: np.ndarray, pesos: np.ndarray, q: np.ndarray) -> np.ndarray:
    orden = np.argsort(valores)
    acumulado = np.cumsum(pesos[orden]) / pesos.sum()
    return valores[orden][np.searchsorted(acumulado, q)]


def cortes(df: pd.DataFrame, columna: str, paso: float) -> list[float]:
    """Cortes redondos que dejan una cantidad parecida de hogares en cada color."""
    d = df[(df["n_hog"] >= 10) & df[columna].notna()]
    q = np.arange(1, CLASES) / CLASES
    c = cuantil_ponderado(d[columna].to_numpy(float), d["n_hog"].to_numpy(float), q)
    c = np.round(c / paso) * paso
    # Si dos cortes coinciden tras redondear, el siguiente sube un paso.
    for i in range(1, len(c)):
        c[i] = max(c[i], c[i - 1] + paso)
    return [float(x) for x in c]


MENORES = {"de", "del", "la", "las", "los", "el", "y", "e"}


def nombre_propio(texto: str) -> str:
    """'EX FUNDO LO CARVALLO DEL ALTO' -> 'Ex Fundo Lo Carvallo del Alto'."""
    palabras = texto.lower().split()
    return " ".join(
        w if i and w in MENORES else w[:1].upper() + w[1:] for i, w in enumerate(palabras)
    )


def nombres(g: gpd.GeoDataFrame) -> pd.Series:
    """Nombre de entidades rurales y aldeas; las manzanas y zonas urbanas solo tienen código."""
    rural = g["tipo"].isin(["entidad_rural", "aldea"])
    if "categoria" in g:
        rural |= g["categoria"].eq("Aldea").fillna(False)
    nombre = g["entidad"].where(rural)
    if "localidad" in g:
        sin_nombre = rural & nombre.eq("INDETERMINADA").fillna(False)
        nombre = nombre.mask(sin_nombre, "SECTOR " + g["localidad"].astype("string"))
    nombre = nombre.map(nombre_propio, na_action="ignore").astype(object)
    return nombre.replace("Sector Indeterminada", "Entidad sin nombre")


def preparar(g: gpd.GeoDataFrame, gse: pd.DataFrame) -> gpd.GeoDataFrame:
    """Deja solo lo que el sitio necesita, con nombres cortos para pesar menos."""
    con = g["con_datos"].astype(bool) & (g["n_hog"].fillna(0) > 0)
    datos = {
        "id": g["id"].astype(str),
        "t": g["tipo"].astype(str),
        "cut": g["cut"].astype("int32"),
        "nom": nombres(g),
        "hog": g["n_hog"].where(con).astype("Int32"),
        "per": g["n_per"].astype("Int32"),
        "poc": (con & (g["n_hog"] < 10).fillna(False)).astype("int32"),
    }
    for corto, (columna, _) in CAPAS.items():
        datos[corto] = g[columna].where(con).astype("float64")
    e = gse.reindex(g["id"].astype(str)).set_axis(g.index)
    for corto, (columna, _) in ESTIMADAS.items():
        datos[corto] = e[columna].astype("float64").where(con)
    datos["top"] = e["probable"].astype("Int32").where(con)
    # En décimas de punto: los siete grupos y los márgenes de ABC1 y de D y E.
    cols = [f"gse_{x}" for x in GRUPOS] + ["abc1_min", "abc1_max", "de_min", "de_max"]
    hay = e["abc1"].notna()
    decimas = (10 * e.loc[hay, cols]).round().astype(int).astype(str)
    datos["g"] = decimas.agg(",".join, axis=1).reindex(g.index)
    return gpd.GeoDataFrame(datos, geometry=g.geometry, crs=g.crs)


def escribir_teselas(g: gpd.GeoDataFrame, nombre: str, zmin: int, zmax: int) -> Path:
    ruta = SALIDA / f"{nombre}.pmtiles"
    ruta.unlink(missing_ok=True)
    pyogrio.write_dataframe(
        g, ruta, driver="PMTiles", layer=nombre,
        dataset_options={
            "MINZOOM": zmin, "MAXZOOM": zmax, "NAME": nombre,
            "MAX_SIZE": 3_000_000, "MAX_FEATURES": 200_000,
        },
    )
    return ruta


def zoom_para(limites: pd.DataFrame, minimo: float, maximo: float) -> pd.Series:
    """Zoom con el que la unidad ocupa buena parte de una ventana de unos 400 píxeles."""
    ancho = limites["maxx"] - limites["minx"]
    alto = (limites["maxy"] - limites["miny"]) / np.cos(np.radians(33.5))
    lado = np.maximum(ancho, alto).clip(lower=1e-5)
    return np.log2(360 * 200 / 512 / lado).clip(minimo, maximo).round(1)


def escribir_codigos(unidades: gpd.GeoDataFrame, lejana: gpd.GeoDataFrame) -> None:
    """{comuna: {resto del código: [longitud, latitud, zoom]}}; el sitio lo baja al buscar."""
    zonas = lejana[lejana["tipo"] != "entidad_rural"]
    datos: dict[str, dict] = {}
    for g, minimo, maximo in ((unidades, ZOOM_MANZANAS, 16), (zonas, 9, ZOOM_MANZANAS - 0.1)):
        p, z = g.geometry.representative_point(), zoom_para(g.geometry.bounds, minimo, maximo)
        for i, x, y, k in zip(g["id"], p.x.round(5), p.y.round(5), z):
            datos.setdefault(i[:5], {})[i[5:]] = [x, y, k]
    (SALIDA / "codigos.json").write_text(
        json.dumps(datos, separators=(",", ":")) + "\n", encoding="utf-8")


def escribir_comunas() -> pd.Series:
    limites = gpd.read_parquet(
        next(CRUDOS.glob("cartografia_censo2024_R13/*_Comunal.parquet")),
        columns=["CUT", "SHAPE"],
    ).rename_geometry("geometry")
    valores = pd.read_csv(LIMPIOS / "rm_comunas.csv", index_col="CUT", encoding="utf-8-sig")
    region = valores.loc[13]
    gse = pd.read_csv(LIMPIOS / "rm_gse_comunas.csv", index_col="cut").rename(columns={"abc1": "abc"})
    valores = valores.join(gse)
    g = limites.to_crs(32719)
    # Simplifica todo junto para que los límites vecinos sigan calzando.
    g["geometry"] = shapely.set_precision(shapely.coverage_simplify(g.geometry.values, 25), 1)
    puntos = g.geometry.representative_point().to_crs(4326)
    g = g.to_crs(4326).join(valores, on="CUT")
    g["lon"], g["lat"] = puntos.x.round(5), puntos.y.round(5)
    g = g.rename(columns={"CUT": "cut", "n_hog": "hog", "n_per": "per",
                          **{col: corto for corto, (col, _) in CAPAS.items()}})
    grupos = [f"gse_{x}" for x in GRUPOS]
    g = g[["cut", "comuna", "hog", "per", *CAPAS, *ESTIMADAS, *grupos, "lon", "lat", "geometry"]].sort_values("cut")
    ruta = SALIDA / "comunas.geojson"
    ruta.unlink(missing_ok=True)
    g.to_file(ruta, driver="GeoJSON", COORDINATE_PRECISION=5)
    return region


def main() -> int:
    if not all((LIMPIOS / f).exists() for f in ("rm_zonas.parquet", "rm_gse.parquet")):
        print("ERROR: corre antes scripts/limpiar_censo.py y scripts/estimar_gse.py", file=sys.stderr)
        return 1
    SALIDA.mkdir(parents=True, exist_ok=True)
    unidades = gpd.read_parquet(LIMPIOS / "rm_unidades.parquet")
    zonas = gpd.read_parquet(LIMPIOS / "rm_zonas.parquet")
    rurales = unidades[unidades["tipo"] == "entidad_rural"]
    lejana = pd.concat([zonas.assign(con_datos=True), rurales], ignore_index=True)

    gse = pd.read_parquet(LIMPIOS / "rm_gse.parquet")
    por_zona = gse[gse["nivel"] == "zona"].set_index("id")
    por_manzana = gse[gse["nivel"] == "manzana"].set_index("id")
    validacion = json.loads((RAIZ / "modelo" / "validacion.json").read_text(encoding="utf-8"))
    grupos_rm = validacion["rm"]
    region_gse = {
        "abc": round(grupos_rm["C1b"] + grupos_rm["C1a"] + grupos_rm["AB"], 1),
        "de": round(grupos_rm["E"] + grupos_rm["D"], 1),
    }

    region = escribir_comunas()
    capas = {
        corto: {
            "columna": columna,
            "cortes": cortes(unidades, columna, paso),
            "region": float(region[columna]),
        }
        for corto, (columna, paso) in CAPAS.items()
    }
    for corto, (columna, paso) in ESTIMADAS.items():
        capas[corto] = {"columna": columna, "cortes": cortes(por_manzana, columna, paso),
                        "region": region_gse[corto]}
    meta = {"zoom_manzanas": ZOOM_MANZANAS, "hogares_region": int(region["n_hog"]),
            "errores": {k: validacion[v]["error_medio"] for k, v in (("abc", "abc1"), ("de", "de"))},
            "margenes": {k: int(v) for k, v in validacion["margen_abc1_por_hogares"].items()},
            "grupos_region": [grupos_rm[x] for x in GRUPOS], "capas": capas}
    (SALIDA / "capas.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    escribir_codigos(unidades, lejana)
    escribir_teselas(preparar(lejana, por_zona), "zonas", 7, ZOOM_MANZANAS - 1)
    escribir_teselas(preparar(unidades, por_manzana), "manzanas", ZOOM_MANZANAS, ZOOM_MAXIMO)
    for ruta in sorted(SALIDA.iterdir()):
        print(f"{ruta.name:20} {ruta.stat().st_size / 1e6:6.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
