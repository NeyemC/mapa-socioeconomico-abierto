#!/usr/bin/env python3
"""Estima la distribución de hogares por grupo socioeconómico (GSE AIM 2023) en cada manzana.

Uso:
    python3 scripts/estimar_gse.py              # Región Metropolitana
    python3 scripts/estimar_gse.py --region 1   # otra región (Tarapacá)

1. Clasifica los hogares de Casen 2024 con la matriz GSE AIM 2023.
2. Aprende, por conglomerado, cómo se relaciona la composición de los hogares con el GSE,
   usando solo variables que también publica el Censo.
3. Aplica esa relación a cada manzana y entidad rural de la región.
4. Ajusta el total regional a Casen. Las comunas no se ajustan: sirven para validar.
5. Suma las manzanas para obtener zonas y comunas, así todo es coherente.

Escribe, con el número de región, data/processed/r13_gse.parquet, r13_gse_comunas.csv
y modelo/validacion_r13.json.
"""
from __future__ import annotations

import json
import sys
import warnings

import numpy as np
import pandas as pd
import pyreadr
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import limpiar_censo as l

GRUPOS = ["E", "D", "C3", "C2", "C1b", "C1a", "AB"]
ABC1, DE = [4, 5, 6], [0, 1]
# Índice NSE: puntaje de cada grupo, de E = 0 a AB = 100, con distancias iguales.
# Es una definición de este proyecto, no de AIM. El índice es el promedio de los hogares.
PUNTAJE = np.arange(7) * 100 / 6
CASEN = l.RAIZ / "data" / "raw" / "casen"
MATRIZ = l.RAIZ / "modelo" / "matriz_gse_aim_2023.csv"
# Límites de ingreso per cápita equivalente del manual, en pesos de noviembre de 2022.
TRAMOS = np.array([163, 285, 496, 866, 1510, 2633]) * 1000
IPC = 1.048 * 1.042  # INE: noviembre 2022-2023 y noviembre 2023-2024
REPLICAS = 100
SEMILLA = 2024
CENSO = sorted(
    set(l.CONTEOS)
    | {"n_cine_secundaria", "n_ocupado", "n_desocupado", "n_fuera_fuerza_trabajo",
       "n_edad_0_5", "n_edad_6_13", "n_hog_unipersonales"}
)
COLUMNAS_CASEN = [
    "folio", "id_persona", "region", "cod_upm", "estrato", "expr", "pco1", "edad", "numper",
    "e6a", "educc", "esc", "activ", "oficio1_08", "oficio4_08", "yautcor", "ymonecorh",
]


# ---------------------------------------------------------------- Casen
def clasificar_personas(d: pd.DataFrame) -> pd.DataFrame:
    """Códigos de educación (1-5) y ocupación (1-6) del manual AIM."""
    nivel, tipo = d["educc"], d["e6a"]
    d["edu"] = np.select(
        [tipo.isin([14, 15]), nivel.isin([0, 1]), nivel == 2, nivel.isin([3, 4]),
         (nivel == 6) & (tipo == 13), nivel.isin([5, 6])],
        [5, 1, 2, 3, 5, 4], default=0,
    )
    # Casen no pregunta la última ocupación de quienes no trabajan: van a «sin información» (3).
    ciuo = {1: 6, 2: 6, 3: 5, 4: 4, 5: 3, 6: 3, 7: 2, 8: 3, 9: 1, 0: 5}
    d["ocu"] = d["oficio1_08"].map(ciuo).where(d["activ"] == 1).fillna(3).astype(int)
    d.loc[(d["activ"] == 1) & (d["oficio4_08"] // 100 == 1), "ocu"] = 6  # oficiales FF.AA.
    return d


def asignar_gse(edu, ocu, ingreso, personas, matriz: np.ndarray, ajuste: float) -> np.ndarray:
    """GSE de 0 (E) a 6 (AB); -1 si falta la educación."""
    equivalente = np.asarray(ingreso, float) / np.asarray(personas, float) ** 0.7
    tramo = np.searchsorted(TRAMOS * ajuste, equivalente, side="right")
    edu, ocu = np.asarray(edu), np.asarray(ocu)
    return np.where(edu > 0, matriz[np.maximum(edu, 1) - 1, ocu - 1, tramo], -1)


def leer_matriz() -> np.ndarray:
    m = pd.read_csv(MATRIZ).sort_values(["educacion", "ocupacion"])
    celdas = m.filter(like="tramo_").map(GRUPOS.index).to_numpy()
    return celdas.reshape(5, 6, 7)


def leer_casen() -> tuple[pd.DataFrame, pd.DataFrame]:
    d = next(iter(pyreadr.read_r(str(CASEN / "casen_2024.RData")).values()))[COLUMNAS_CASEN]
    c = next(iter(pyreadr.read_r(str(CASEN / "casen_2024_provincia_comuna.RData")).values()))
    d = d.merge(c[["folio", "id_persona", "comuna"]], on=["folio", "id_persona"], validate="1:1")
    d = clasificar_personas(d[d["pco1"] != 15].copy())  # sin servicio doméstico puertas adentro
    d["comuna"] = d["comuna"].astype(int)
    # Principal sostenedor: quien más ingreso aporta; en empate, la jefatura.
    d["aporte"], d["jefe"] = d["yautcor"].fillna(0), d["pco1"] == 1
    h = d.sort_values(["folio", "aporte", "jefe"], ascending=[True, False, False])
    h = h.drop_duplicates("folio").copy()
    h["gse"] = asignar_gse(h["edu"], h["ocu"], h["ymonecorh"], h["numper"], leer_matriz(), IPC)
    h = h[h["gse"] >= 0]
    return d[d["folio"].isin(set(h["folio"]))], h


def indicadores_casen(d: pd.DataFrame, h: pd.DataFrame, clave: str, pesos=False) -> pd.DataFrame:
    w = d["expr"] if pesos else pd.Series(1.0, index=d.index)
    wh = h["expr"] if pesos else pd.Series(1.0, index=h.index)

    def personas(num, den):
        return (w * (num & den)).groupby(d[clave]).sum() / (w * den).groupby(d[clave]).sum()

    def hogares(x):
        return (wh * x).groupby(h[clave]).sum() / wh.groupby(h[clave]).sum()

    adulto, pet, todos = d["edad"] >= 18, d["edad"] >= 15, d["edad"] >= 0
    ocupado = (d["activ"] == 1) & d["oficio1_08"].between(0, 9)
    con_esc = adulto & (d["esc"] >= 0)
    f = {
        "esc": (w * d["esc"].where(con_esc, 0)).groupby(d[clave]).sum()
        / (w * con_esc).groupby(d[clave]).sum(),
        "ter": personas(d["educc"] == 6, adulto),
        "sec": personas(d["educc"].isin([4, 5]), adulto),
        **{f"ciuo{i}": personas(d["oficio1_08"] == i, ocupado) for i in range(1, 10)},
        "ocup": personas(d["activ"] == 1, pet),
        "p60": personas(d["edad"] >= 60, todos),
        "nin": personas(d["edad"] < 14, todos),
        "tam": hogares(h["numper"]),
        "uni": hogares(h["numper"] == 1),
    }
    return pd.DataFrame(f)


# ---------------------------------------------------------------- Censo
def indicadores_censo(c: pd.DataFrame) -> pd.DataFrame:
    def s(*cols):
        return l.suma(c, list(cols)).astype(float)

    def razon(a, b):
        return a / b.where(b > 0)

    adultos, personas, hogares = s(*l.ADULTOS), s("n_per"), s("n_hog")
    ciuo = s(*l.CIUO)
    pet = s("n_ocupado", "n_desocupado", "n_fuera_fuerza_trabajo")
    f = {
        "esc": c["escolaridad"].astype(float),
        "ter": razon(s("n_cine_terciaria_maestria_doctorado"), adultos),
        "sec": razon(s("n_cine_secundaria"), adultos),
        **{f"ciuo{i}": razon(s(f"n_ciuo_{i}"), ciuo) for i in range(1, 10)},
        "ocup": razon(s("n_ocupado"), pet),
        "p60": razon(s("n_edad_60_mas"), personas),
        "nin": razon(s("n_edad_0_5", "n_edad_6_13"), personas),
        "tam": razon(s("en_hogares"), hogares),
        "uni": razon(s("n_hog_unipersonales"), hogares),
    }
    return pd.DataFrame(f)


def leer_censo() -> pd.DataFrame:
    """Una fila por manzana o entidad de la región, con la zona a la que pertenece."""
    ruta = next(l.CRUDOS.glob("base_manzana_entidad_cpv24/*.csv"))
    ident = ["CONTENEDOR_COMUNAL", "COD_REGION", "CUT", "COMUNA", "MANZENT", "AREA_C",
             "CATEGORIA", "ID_ZONA", "ID_ENTIDAD"]
    t = pd.read_csv(ruta, sep=";", dtype="string", encoding="utf-8-sig",
                    usecols=[*ident, l.ESCOLARIDAD, l.PERSONAS_HOGAR, *CENSO])
    t = t[t["COD_REGION"] == str(l.REGION)].reset_index(drop=True)
    medidas = [l.ESCOLARIDAD, l.PERSONAS_HOGAR, *CENSO]
    t[medidas] = t[medidas].apply(l.a_numero).astype(float)
    t["en_hogares"] = t["n_per"] - l.personas_colectivas(t)
    t["CUT"] = t["CUT"].astype(int)
    return t


def agregar_censo(t: pd.DataFrame, clave) -> pd.DataFrame:
    adultos = t[l.ADULTOS].sum(axis=1).where(t[l.ESCOLARIDAD].notna())
    x = t[[*CENSO, "en_hogares"]].groupby(clave).sum()
    x["escolaridad"] = (t[l.ESCOLARIDAD] * adultos).groupby(clave).sum() / adultos.groupby(clave).sum()
    return x


def asignar_zona(t: pd.DataFrame) -> pd.Series:
    """Zona censal en ciudades, aldea completa o entidad rural (igual que el mapa).

    En el csv los códigos largos vienen en notación científica, así que la zona y la
    aldea se toman de la cartografía, que conserva todos los dígitos.
    """
    ruta = l.capa_censal("Manzanas")
    m = pd.read_parquet(ruta, columns=["MANZENT", "ID_ZONA", "ID_ENTIDAD", "CATEGORIA"])
    codigo = m["ID_ENTIDAD"].where(m["CATEGORIA"] == "Aldea", m["ID_ZONA"])
    mapa = pd.Series(
        codigo.astype("Int64").astype("string").to_numpy(),
        index=m["MANZENT"].astype("Int64").astype("string"),
    )
    zona = t["MANZENT"].map(mapa).astype("string").fillna(t["MANZENT"])
    return zona.where(t["CONTENEDOR_COMUNAL"] != "1", "contenedor-" + t["CUT"].astype("string"))


# ---------------------------------------------------------------- Modelo
def entrenar(x: pd.DataFrame, s: np.ndarray, n: np.ndarray):
    """Regresión logística multinomial sobre proporciones, ponderada por hogares."""
    k = len(x)
    y = np.repeat(np.arange(7), k)
    w = (s * n[:, None]).T.ravel()
    usar = w > 0
    m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500))
    m.fit(np.tile(x.to_numpy(), (7, 1))[usar], y[usar], logisticregression__sample_weight=w[usar])
    return lambda z: m.predict_proba(z.to_numpy())


def calibrar(p: np.ndarray, hogares: np.ndarray, objetivo: np.ndarray) -> np.ndarray:
    """Factores por grupo para que el total regional coincida con Casen."""
    factor = np.ones(7)
    for _ in range(200):
        q = p * factor
        q /= q.sum(1, keepdims=True)
        total = (q * hogares[:, None]).sum(0) / hogares.sum()
        factor *= objetivo / total
    return q


def distribucion(h: pd.DataFrame, clave: str) -> pd.DataFrame:
    s = pd.crosstab(h[clave], h["gse"], values=h["expr"], aggfunc="sum", normalize="index")
    return s.reindex(columns=range(7)).fillna(0)


def error_de_area(d: pd.DataFrame, h: pd.DataFrame, x: pd.DataFrame, cols: list[int] | None) -> float:
    """Desviación que comparten hogares vecinos y que su composición no explica (en proporción).

    Se ajusta un modelo por hogar y se mide cuánto se parecen los residuos de hogares
    distintos del mismo conglomerado. Es lo que el modelo no puede ver del barrio.
    Sin grupos, se calcula para el puntaje del índice, en puntos.
    """
    xh = indicadores_casen(d, h, "folio").reindex(h["folio"]).fillna(x.mean())[x.columns]
    if cols is None:
        y = PUNTAJE[h["gse"].to_numpy(int)]
        previsto = make_pipeline(StandardScaler(), LinearRegression()).fit(xh, y).predict(xh)
    else:
        y = h["gse"].isin(cols).to_numpy(float)
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500)).fit(xh, y > 0)
        previsto = m.predict_proba(xh)[:, 1]
    r = pd.DataFrame({"u": h["cod_upm"].to_numpy(), "r": y - previsto})
    a = r.groupby("u")["r"].agg(["sum", "size", lambda v: (v**2).sum()])
    a.columns = ["s", "n", "s2"]
    pares = (a["n"] * (a["n"] - 1)).sum()
    return float(np.sqrt(max(((a["s"] ** 2) - a["s2"]).sum() / pares, 0)))


def resumir(p: np.ndarray, hogares: np.ndarray, clave: pd.Series) -> pd.DataFrame:
    """Promedio ponderado por hogares de las manzanas de cada zona o comuna."""
    q = pd.DataFrame(p * hogares[:, None]).groupby(clave.to_numpy()).sum()
    return q.div(pd.Series(hogares).groupby(clave.to_numpy()).sum(), axis=0)


def puntos(p: np.ndarray, medida: str) -> np.ndarray:
    """ABC1 y D y E en porcentaje, o el índice NSE en puntos, de cada fila."""
    if medida == "nse":
        return p @ PUNTAJE
    return 100 * p[:, ABC1 if medida == "abc1" else DE].sum(axis=1)


def error_estandar(var_hogares, hogares, var_modelo, area: float):
    """Suma el azar de tener pocos hogares, el efecto de barrio y la incertidumbre del modelo."""
    return np.sqrt(var_hogares / hogares + area**2 + var_modelo)


def main() -> int:
    l.elegir_region("Estima el GSE de cada manzana de una región.")
    warnings.filterwarnings("ignore", category=FutureWarning)
    d, h = leer_casen()
    x = indicadores_casen(d, h, "cod_upm")
    x = x.fillna(x.mean())
    s = distribucion(h, "cod_upm").loc[x.index].to_numpy()
    info = h.groupby("cod_upm").agg(comuna=("comuna", "first"), region=("region", "first"),
                                    estrato=("estrato", "first"), n=("expr", "size")).loc[x.index]
    n = info["n"].to_numpy(float)
    de_region = h[h["region"] == l.REGION]
    objetivo = de_region.groupby("gse")["expr"].sum().reindex(range(7)).to_numpy()
    objetivo = objetivo / objetivo.sum()

    t = leer_censo()
    t["zona"] = asignar_zona(t)
    t["escolaridad"] = t[l.ESCOLARIDAD]
    # El Censo y Casen miden casi lo mismo; se descuenta la diferencia media regional.
    con_casen = ~t["CUT"].astype(int).isin(l.comunas_sin_casen())
    unica = pd.Series(0, index=t.index[con_casen])
    brecha = (
        indicadores_censo(agregar_censo(t[con_casen], unica)).iloc[0]
        - indicadores_casen(d[d["region"] == l.REGION].assign(r=0), de_region.assign(r=0), "r", True).iloc[0]
    )[x.columns]
    hogares_region = t["n_hog"].sum()
    xm = indicadores_censo(t)[x.columns] - brecha
    # Casen no encuesta recintos colectivos. Donde pesan mucho, los datos por persona
    # describen al recinto y no a los pocos hogares de la manzana: no se estima.
    validas = (t["n_hog"] > 0) & xm.notna().all(axis=1) & ~l.es_colectiva(t) & con_casen
    t, xm = t[validas].reset_index(drop=True), xm[validas].reset_index(drop=True)
    hog = t["n_hog"].to_numpy()

    p = calibrar(entrenar(x, s, n)(xm), hog, objetivo)

    # Réplicas: se remuestrean conglomerados dentro de su estrato y se repite todo.
    rng = np.random.default_rng(SEMILLA)
    por_estrato = [np.flatnonzero(info["estrato"] == e) for e in info["estrato"].unique()]
    obj_upm = h.pivot_table(index="cod_upm", columns="gse", values="expr", aggfunc="sum",
                            fill_value=0).loc[x.index].to_numpy()
    es_region = (info["region"] == l.REGION).to_numpy()
    niveles = {"manzana": t["MANZENT"], "zona": t["zona"]}
    rep = {k: [] for k in niveles}
    for _ in range(REPLICAS):
        i = np.concatenate([rng.choice(e, len(e)) for e in por_estrato])
        o = obj_upm[i[es_region[i]]].sum(0)
        q = calibrar(entrenar(x.iloc[i], s[i], n[i])(xm), hog, o / o.sum())
        for k, clave in niveles.items():
            z = q if k == "manzana" else resumir(q, hog, clave).to_numpy()
            rep[k].append(np.c_[z[:, ABC1].sum(1), z[:, DE].sum(1), z @ PUNTAJE].astype("float32"))
    area = [error_de_area(d, h, x, c) for c in (ABC1, DE, None)]

    partes = []
    for k, clave in niveles.items():
        if k == "manzana":
            q, hq, ids, cut = p, hog, clave.to_numpy(), t["CUT"].to_numpy()
        else:
            q = resumir(p, hog, clave)
            ids = q.index.to_numpy()
            hq = t.groupby("zona")["n_hog"].sum().loc[ids].to_numpy()
            cut, q = t.groupby("zona")["CUT"].first().loc[ids].to_numpy(), q.to_numpy()
        r = pd.DataFrame(100 * q, columns=[f"gse_{g}" for g in GRUPOS]).round(1)
        r.insert(0, "id", ids.astype(str))
        r.insert(1, "nivel", k)
        r["cut"], r["n_hog"] = cut, hq
        r["probable"] = q.argmax(1)
        var = np.stack(rep[k]).var(axis=0)
        for j, (col, grupos) in enumerate((("abc1", ABC1), ("de", DE))):
            v = q[:, grupos].sum(1)
            margen = 1.645 * error_estandar(v * (1 - v), hq, var[:, j], area[j])
            r[col] = (100 * v).round(1)
            r[f"{col}_min"] = (100 * (v - margen)).clip(0, 100).round(1)
            r[f"{col}_max"] = (100 * (v + margen)).clip(0, 100).round(1)
        v = q @ PUNTAJE
        margen = 1.645 * error_estandar(q @ PUNTAJE**2 - v**2, hq, var[:, 2], area[2])
        r["nse"] = v.round(1)
        r["nse_min"], r["nse_max"] = (v - margen).clip(0, 100).round(1), (v + margen).clip(0, 100).round(1)
        partes.append(r)
    r = pd.concat(partes, ignore_index=True)
    r = r[~r["id"].str.startswith("contenedor")]
    r = r[~r["id"].isin(t.loc[t["CONTENEDOR_COMUNAL"] == "1", "MANZENT"])]
    r.to_parquet(l.procesado("gse.parquet"), index=False)

    # Validación: cada comuna se predice sin su propia muestra y se compara con Casen.
    pc = np.zeros_like(p)
    codigos = np.random.default_rng(SEMILLA).permutation(t["CUT"].unique())
    for fuera in np.array_split(codigos, min(8, len(codigos))):
        i, ix = ~info["comuna"].isin(fuera).to_numpy(), t["CUT"].isin(fuera).to_numpy()
        pc[ix] = entrenar(x[i], s[i], n[i])(xm[ix])
    pc = resumir(calibrar(pc, hog, objetivo), hog, t["CUT"])
    directo, tam = distribucion(de_region, "comuna"), de_region.groupby("comuna").size()
    c = tam.index[tam >= 200]
    val = {"comunas_comparadas": len(c), "hogares_casen": len(de_region), "variables": len(x.columns)}
    for nombre in ("abc1", "de", "nse"):
        a, b = (puntos(t.loc[c].to_numpy(), nombre) for t in (pc, directo))
        val[nombre] = {
            "error_medio": round(float(np.abs(a - b).mean()), 1),
            "sesgo": round(float((a - b).mean()), 1),
            # Con muy pocas comunas la correlación no dice nada.
            "correlacion": round(float(np.corrcoef(a, b)[0, 1]), 3) if len(c) >= 5 else None,
        }
    # Prueba más dura: el modelo no ve ningún hogar de la región ni se ajusta a su total.
    pr = entrenar(x[~es_region], s[~es_region], n[~es_region])(x[es_region])
    peso = obj_upm[es_region].sum(1)
    pr = (pr * peso[:, None]).sum(0) / peso.sum()
    val["sin_ver_la_region"] = {
        nombre: {"modelo": round(float(puntos(pr[None], nombre)[0]), 1),
                 "casen": round(float(puntos(objetivo[None], nombre)[0]), 1)}
        for nombre in ("abc1", "de", "nse")
    }
    val["error_de_area_pts"] = {"abc1": round(100 * area[0], 1), "de": round(100 * area[1], 1), "nse": round(area[2], 1)}
    m = r[r["nivel"] == "manzana"]
    for medida in ("abc1", "nse"):
        semi = (m[f"{medida}_max"] - m[f"{medida}_min"]) / 2
        val[f"margen_{medida}_por_hogares"] = {
            nombre: round(float(semi[(m["n_hog"] >= a) & (m["n_hog"] < b)].median()), 0)
            for nombre, a, b in (("1-9", 1, 10), ("10-19", 10, 20), ("20-39", 20, 40),
                                 ("40-99", 40, 100), ("100+", 100, 1e9))
        }
    pais = h.groupby("gse")["expr"].sum().reindex(range(7)).to_numpy()
    val["nse_region"] = round(float(objetivo @ PUNTAJE), 1)
    val["nse_pais"] = round(float(pais @ PUNTAJE / pais.sum()), 1)
    val["region"] = dict(zip(GRUPOS, (100 * objetivo).round(1).tolist()))
    (l.RAIZ / "modelo" / f"validacion_{l.prefijo()}.json").write_text(
        json.dumps(val, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rc = (100 * resumir(p, hog, t["CUT"])).set_axis([f"gse_{g}" for g in GRUPOS], axis=1)
    rc["abc1"], rc["de"] = rc.iloc[:, ABC1].sum(axis=1), rc.iloc[:, DE].sum(axis=1)
    rc["nse"] = rc.iloc[:, :7].to_numpy() @ PUNTAJE / 100
    rc.index.name = "cut"
    rc.round(1).to_csv(l.procesado("gse_comunas.csv"))
    print(json.dumps(val, indent=1, ensure_ascii=False))
    print(f"{len(m):,} manzanas y entidades con estimación; "
          f"{100 * m['n_hog'].sum() / hogares_region:.1f} % de los hogares")
    return 0


if __name__ == "__main__":
    sys.exit(main())
