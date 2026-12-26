#!/usr/bin/env python3
"""Busca estimaciones sospechosas antes de publicar una región.

Uso:
    python3 scripts/revisar_gse.py              # Región Metropolitana
    python3 scripts/revisar_gse.py --region 1   # otra región (Tarapacá)

Marca las manzanas y entidades donde:
- hay más personas por hogar que en cualquier conglomerado de Casen;
- el ABC1 está muy lejos de lo habitual para su escolaridad;
- el ABC1 es muy distinto al de sus vecinas y la escolaridad no lo explica.

Una marca no es un error: es un lugar que conviene mirar. Muchas son manzanas chicas.
Escribe data/processed/r13_revisar.csv, con el número de región.
"""
from __future__ import annotations

import sys

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

import limpiar_censo as l

MAX_PERSONAS_HOGAR = 8  # el máximo entre los conglomerados de Casen 2024 es 8,0
LEJOS_ESCOLARIDAD = 50  # puntos de ABC1
LEJOS_VECINAS = 40  # puntos de ABC1
RADIO = 400  # metros
VECINAS = 10


def promedio_vecinas(xy: np.ndarray, hogares: np.ndarray, valores: np.ndarray) -> np.ndarray:
    """Promedio ponderado por hogares de las vecinas a menos de RADIO; nulo si son menos de 5."""
    k = min(VECINAS + 1, len(xy))
    distancia, i = cKDTree(xy).query(xy, k=k)
    peso = (distancia[:, 1:] < RADIO) * hogares[i[:, 1:]]
    total = peso.sum(axis=1)
    suma = (peso * valores[i[:, 1:]]).sum(axis=1)
    return np.where((peso > 0).sum(axis=1) >= 5, suma / np.maximum(total, 1), np.nan)


def revisar(d: pd.DataFrame, xy: np.ndarray) -> pd.DataFrame:
    """Agrega las columnas de contraste y el motivo; devuelve solo las filas marcadas."""
    d = d.copy()
    hogares, abc1 = d["n_hog"].to_numpy(float), d["abc1"].to_numpy(float)
    escolaridad = d["escolaridad_18"].to_numpy(float)
    tramo = pd.Series(np.floor(escolaridad * 2), index=d.index)
    d["abc1_habitual"] = d["abc1"].groupby(tramo).transform("median")
    d["abc1_vecinas"] = promedio_vecinas(xy, hogares, abc1).round(1)
    dif = abc1 - d["abc1_vecinas"]
    respaldo = np.sign(dif) * (escolaridad - promedio_vecinas(xy, hogares, escolaridad))
    motivos = {
        "personas por hogar": d["n_per"] - d["personas_colectivas"] > MAX_PERSONAS_HOGAR * d["n_hog"],
        "escolaridad": (d["abc1"] - d["abc1_habitual"]).abs() > LEJOS_ESCOLARIDAD,
        "vecinas": (dif.abs() > LEJOS_VECINAS) & (respaldo < 1),
    }
    d["motivo"] = ""
    for nombre, marca in motivos.items():
        d.loc[marca.fillna(False).astype(bool), "motivo"] += nombre + "; "
    d["motivo"] = d["motivo"].str.removesuffix("; ")
    return d[d["motivo"] != ""].sort_values("n_hog", ascending=False)


def main() -> int:
    l.elegir_region("Busca estimaciones sospechosas en una región.")
    g = pd.read_parquet(l.procesado("gse.parquet"))
    g = g[g["nivel"] == "manzana"].set_index("id")[["abc1", "abc1_min", "abc1_max", "de"]]
    u = gpd.read_parquet(l.procesado("unidades.parquet")).set_index("id").loc[g.index]
    c = u.geometry.to_crs(l.CRS_METROS).centroid
    columnas = ["comuna", "tipo", "n_per", "n_hog", "personas_colectivas", "escolaridad_18",
                "pct_directivos_profesionales"]
    r = revisar(u[columnas].join(g), np.c_[c.x, c.y])
    ruta = l.procesado("revisar.csv")
    r.to_csv(ruta, encoding="utf-8-sig")
    print(f"{len(r)} de {len(g):,} manzanas y entidades para mirar; {int(r['n_hog'].sum()):,} hogares")
    print(r["motivo"].value_counts().to_string())
    print(f"Lista en {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
