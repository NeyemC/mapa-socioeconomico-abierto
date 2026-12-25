#!/usr/bin/env python3
"""Convierte los datos limpios en los archivos que usa el sitio (carpeta sitio/datos).

Uso:
    python3 scripts/generar_mapa.py

Escribe:
    zonas.pmtiles      vista lejana: zonas censales, aldeas y entidades rurales
    manzanas.pmtiles   vista cercana: manzanas y entidades rurales
    comunas.geojson    límites y promedios comunales
    capas.json         cortes de color y promedio regional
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


def preparar(g: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Deja solo lo que el sitio necesita, con nombres cortos para pesar menos."""
    con = g["con_datos"].astype(bool) & (g["n_hog"].fillna(0) > 0)
    datos = {
        "id": g["id"].astype(str),
        "t": g["tipo"].astype(str),
        "cut": g["cut"].astype("int32"),
        "hog": g["n_hog"].where(con).astype("Int32"),
        "per": g["n_per"].astype("Int32"),
        "poc": (con & (g["n_hog"] < 10).fillna(False)).astype("int32"),
    }
    for corto, (columna, _) in CAPAS.items():
        datos[corto] = g[columna].where(con).astype("float64")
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


def escribir_comunas() -> pd.Series:
    limites = gpd.read_parquet(
        next(CRUDOS.glob("cartografia_censo2024_R13/*_Comunal.parquet")),
        columns=["CUT", "SHAPE"],
    ).rename_geometry("geometry")
    valores = pd.read_csv(LIMPIOS / "rm_comunas.csv", index_col="CUT", encoding="utf-8-sig")
    region = valores.loc[13]
    g = limites.to_crs(32719)
    # Simplifica todo junto para que los límites vecinos sigan calzando.
    g["geometry"] = shapely.set_precision(shapely.coverage_simplify(g.geometry.values, 25), 1)
    puntos = g.geometry.representative_point().to_crs(4326)
    g = g.to_crs(4326).join(valores, on="CUT")
    g["lon"], g["lat"] = puntos.x.round(5), puntos.y.round(5)
    g = g.rename(columns={"CUT": "cut", "n_hog": "hog", "n_per": "per",
                          **{col: corto for corto, (col, _) in CAPAS.items()}})
    g = g[["cut", "comuna", "hog", "per", *CAPAS, "lon", "lat", "geometry"]].sort_values("cut")
    ruta = SALIDA / "comunas.geojson"
    ruta.unlink(missing_ok=True)
    g.to_file(ruta, driver="GeoJSON", COORDINATE_PRECISION=5)
    return region


def main() -> int:
    if not (LIMPIOS / "rm_zonas.parquet").exists():
        print("ERROR: corre antes scripts/limpiar_censo.py", file=sys.stderr)
        return 1
    SALIDA.mkdir(parents=True, exist_ok=True)
    unidades = gpd.read_parquet(LIMPIOS / "rm_unidades.parquet")
    zonas = gpd.read_parquet(LIMPIOS / "rm_zonas.parquet")
    rurales = unidades[unidades["tipo"] == "entidad_rural"]
    lejana = pd.concat([zonas.assign(con_datos=True), rurales], ignore_index=True)

    region = escribir_comunas()
    capas = {
        corto: {
            "columna": columna,
            "cortes": cortes(unidades, columna, paso),
            "region": float(region[columna]),
        }
        for corto, (columna, paso) in CAPAS.items()
    }
    meta = {"zoom_manzanas": ZOOM_MANZANAS, "hogares_region": int(region["n_hog"]), "capas": capas}
    (SALIDA / "capas.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    escribir_teselas(preparar(lejana), "zonas", 7, ZOOM_MANZANAS - 1)
    escribir_teselas(preparar(unidades), "manzanas", ZOOM_MANZANAS, ZOOM_MAXIMO)
    for ruta in sorted(SALIDA.iterdir()):
        print(f"{ruta.name:20} {ruta.stat().st_size / 1e6:6.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
