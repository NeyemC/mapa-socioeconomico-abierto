#!/usr/bin/env python3
"""Comprueba si el modelo distingue los sectores dentro de cada comuna.

Uso:
    python3 scripts/validar_subcomunal.py              # Región Metropolitana
    python3 scripts/validar_subcomunal.py --region 1   # otra región (Tarapacá)

La validación comunal puede esconder errores que se compensan al sumar. Aquí se predice
cada conglomerado de Casen con un modelo que no vio su comuna, se ordenan los conglomerados
de cada comuna según el ABC1 estimado y se compara cada parte con lo observado.
Usa los datos de Casen, no los del Censo: evalúa el modelo, no cada manzana del mapa.

Escribe modelo/validacion_subcomunal_r13.json, con el número de región.
"""
from __future__ import annotations

import json
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

import estimar_gse as e
import limpiar_censo as l

MIN_CONGLOMERADOS = 20


def comparar(d: pd.DataFrame, partes: int) -> list[dict]:
    """Modelo y Casen en cada parte de la comuna, de menor a mayor ABC1 estimado."""
    parte = d.groupby("comuna")["abc1_modelo"].transform(
        lambda s: pd.qcut(s.rank(method="first"), partes, labels=False))
    columnas = ["abc1_modelo", "abc1_casen", "de_modelo", "de_casen"]
    return [
        {"parte": int(k) + 1, "conglomerados": len(g), "hogares": int(g["n"].sum()),
         **{c: round(float(np.average(g[c], weights=g["n"])), 1) for c in columnas}}
        for k, g in d.groupby(parte)
    ]


def main() -> int:
    l.elegir_region("Valida el modelo dentro de las comunas de una región.")
    warnings.filterwarnings("ignore", category=FutureWarning)
    d, h = e.leer_casen()
    x = e.indicadores_casen(d, h, "cod_upm")
    x = x.fillna(x.mean())
    s = e.distribucion(h, "cod_upm").loc[x.index].to_numpy()
    info = h.groupby("cod_upm").agg(region=("region", "first"), comuna=("comuna", "first"),
                                    n=("expr", "size")).loc[x.index]
    n = info["n"].to_numpy(float)
    p = np.zeros_like(s)
    for otras, estas in GroupKFold(10).split(x, groups=info["comuna"]):
        p[estas] = e.entrenar(x.iloc[otras], s[otras], n[otras])(x.iloc[estas])
    for nombre, cols in (("abc1", e.ABC1), ("de", e.DE)):
        info[f"{nombre}_modelo"] = 100 * p[:, cols].sum(axis=1)
        info[f"{nombre}_casen"] = 100 * s[:, cols].sum(axis=1)
    r = info[info["region"] == l.REGION]
    r = r.groupby("comuna").filter(lambda g: len(g) >= MIN_CONGLOMERADOS)
    salida = {"comunas": int(r["comuna"].nunique()), "cuartos": comparar(r, 4),
              "tercios_por_comuna": {str(c): comparar(g, 3) for c, g in r.groupby("comuna")}}
    ruta = l.RAIZ / "modelo" / f"validacion_subcomunal_{l.prefijo()}.json"
    ruta.write_text(json.dumps(salida, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{salida['comunas']} comunas con {MIN_CONGLOMERADOS} conglomerados o más")
    print(pd.DataFrame(salida["cuartos"]).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
