#!/usr/bin/env python3
"""Limpia el Censo 2024 de una región y deja una capa de manzanas y entidades rurales.

Uso:
    python3 scripts/limpiar_censo.py              # Región Metropolitana
    python3 scripts/limpiar_censo.py --region 1   # otra región (Tarapacá)

Lee data/raw (ver descargar_datos.py) y escribe en data/processed, con el número de región:
    r13_unidades.parquet  geometría, conteos base e indicadores por unidad
    r13_zonas.parquet     lo mismo por zona censal y aldea, para la vista lejana
    r13_comunas.csv       los mismos indicadores por comuna
    r13_control.json      cuadratura con los totales oficiales del INE

Si los totales no cuadran, termina con error y no escribe las capas.
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

import geopandas as gpd
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
CRUDOS = RAIZ / "data" / "raw" / "censo"
SALIDA = RAIZ / "data" / "processed"
REGION = 13  # se cambia con --region
CRS_METROS = 32719  # WGS 84 / UTM 19S, para medir superficies
POCOS_HOGARES = 10
ESCOLARIDAD = "prom_escolaridad18"
PERSONAS_HOGAR = "prom_per_hog"
MAX_COLECTIVO = 0.2  # proporción de personas en recintos desde la que no se estima el GSE
TOTALES = ["n_per", "n_hog", "n_vp", "n_vp_ocupada"]

CIUO = [f"n_ciuo_{i}" for i in range(10)]
TIPO_VIV = [
    f"n_tipo_viv_{t}"
    for t in ("casa", "depto", "indigena", "pieza", "mediagua", "movil", "otro")
]
ADULTOS = ["n_edad_18_24", "n_edad_25_44", "n_edad_45_59", "n_edad_60_mas"]

# nombre: (columnas del numerador, columnas del denominador)
PORCENTAJES = {
    "pct_terciaria": (["n_cine_terciaria_maestria_doctorado"], ADULTOS),
    "pct_directivos_profesionales": (["n_ciuo_1", "n_ciuo_2"], CIUO),
    "pct_internet_fija": (["n_serv_internet_fija"], ["n_hog"]),
    "pct_hacinamiento": (["n_viv_hacinadas"], TIPO_VIV),
    "pct_departamentos": (["n_tipo_viv_depto"], TIPO_VIV),
    "pct_arriendo": (
        ["n_tenencia_arrendada_contrato", "n_tenencia_arrendada_sin_contrato"],
        ["n_hog"],
    ),
    "pct_60_mas": (["n_edad_60_mas"], ["n_per"]),
}
CONTEOS = sorted(
    {c for num, den in PORCENTAJES.values() for c in num + den} | set(TOTALES)
)
IDENTIFICADORES = [
    "id", "tipo", "cut", "comuna", "id_distrito", "id_zona", "localidad", "entidad", "categoria",
]


class ErrorControl(Exception):
    """Los datos no cumplen un control de calidad."""


def regiones() -> dict:
    """Regiones disponibles, con sus totales oficiales (controles.toml)."""
    return tomllib.loads((RAIZ / "controles.toml").read_text(encoding="utf-8"))


def elegir_region(descripcion: str, argv: list[str] | None = None) -> None:
    """Lee --region y la deja como región de trabajo para todas las funciones."""
    global REGION
    p = argparse.ArgumentParser(description=descripcion)
    p.add_argument("--region", type=int, default=13, choices=sorted(map(int, regiones())))
    REGION = p.parse_args(argv).region


def comunas_sin_casen() -> list[int]:
    """Comunas que Casen no encuesta: se muestran sus datos censales, pero no el GSE."""
    return regiones()[str(REGION)].get("sin_casen", [])


def islas_lejanas() -> list[int]:
    """Comunas tan lejos del continente que quedan fuera de la vista general."""
    return regiones()[str(REGION)].get("islas_lejanas", [])


def superficie(g: gpd.GeoDataFrame) -> pd.Series:
    """Hectáreas. Las islas lejanas se miden en su propio huso, no en el del continente."""
    area = g.geometry.to_crs(CRS_METROS).area / 10_000
    for cut in islas_lejanas():
        isla = g.geometry[g["cut"].eq(cut)]
        area.loc[isla.index] = isla.to_crs(isla.to_crs(4326).estimate_utm_crs()).area / 10_000
    return area


def prefijo() -> str:
    return f"r{REGION:02d}"


def procesado(nombre: str) -> Path:
    return SALIDA / f"{prefijo()}_{nombre}"


def capa_censal(nombre: str) -> Path:
    rutas = list(CRUDOS.glob(f"cartografia_censo2024_R{REGION:02d}/*_{nombre}.parquet"))
    if len(rutas) != 1:
        raise ErrorControl(f"falta la capa {nombre}; corre antes scripts/descargar_datos.py")
    return rutas[0]


def a_numero(serie: pd.Series) -> pd.Series:
    """Convierte texto del INE a número: '*' (suprimido) y vacío quedan nulos."""
    texto = serie.astype("string").str.strip().replace({"*": pd.NA, "": pd.NA})
    return pd.to_numeric(texto.str.replace(",", ".", regex=False)).astype("Float64")


def nombre_comuna(serie: pd.Series) -> pd.Series:
    """'ISLA DE MAIPO' -> 'Isla de Maipo'."""
    r = serie.str.title()
    for mal, bien in ((" De ", " de "), (" Del ", " del "), (" de La ", " de la ")):
        r = r.str.replace(mal, bien, regex=False)
    return r


def suma(df: pd.DataFrame, columnas: list[str]) -> pd.Series:
    """Suma por fila; si falta un sumando suprimido, el resultado es nulo, no menor."""
    return df[columnas].sum(axis=1, skipna=False)


def personas_colectivas(df: pd.DataFrame) -> pd.Series:
    """Personas que no viven en hogares: cárceles, residencias, cuarteles, internados.

    El INE las cuenta en la manzana, pero no en el promedio de personas por hogar. Ese
    promedio viene redondeado a 0,1, así que una diferencia mínima no se considera.
    """
    resto = df["n_per"] - df[PERSONAS_HOGAR] * df["n_hog"]
    return resto.round().where(resto > 0.06 * df["n_hog"], 0).where(df["n_hog"] > 0)


def es_colectiva(df: pd.DataFrame) -> pd.Series:
    """Los datos por persona describen en buena parte a un recinto, no a los hogares."""
    fuera = personas_colectivas(df)
    return ((fuera >= 5) & (fuera > MAX_COLECTIVO * df["n_per"])).fillna(False).astype(bool)


def agregar_porcentajes(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for nombre, (num, den) in PORCENTAJES.items():
        base = suma(df, den)
        df[nombre] = (100 * suma(df, num) / base.where(base > 0)).round(1)
    return df


def leer_capa(nombre: str, tipo: str) -> gpd.GeoDataFrame:
    columnas = [
        "MANZENT", "CUT", "COMUNA", "ID_DISTRITO", "LOCALIDAD", "ENTIDAD", "CATEGORIA",
        "MZ_BASE_CENSO", "prom_escolaridad18", PERSONAS_HOGAR, *CONTEOS, "SHAPE",
    ]
    if tipo == "manzana":
        columnas.append("ID_ZONA")
    g = gpd.read_parquet(capa_censal(nombre), columns=columnas).rename_geometry("geometry")
    g["tipo"] = tipo
    return g


def leer_unidades() -> gpd.GeoDataFrame:
    g = pd.concat(
        [leer_capa("Manzanas", "manzana"), leer_capa("Entidades", "entidad_rural")],
        ignore_index=True,
    )
    # Los códigos vienen como decimales; como texto no pierden dígitos en la web.
    for col in ("MANZENT", "ID_DISTRITO", "ID_ZONA"):
        g[col] = g[col].astype("Int64").astype("string")
    g = g.rename(columns={"MANZENT": "id", "prom_escolaridad18": "escolaridad_18"})
    g.columns = [c if c.startswith("n_") else c.lower() for c in g.columns]
    g["comuna"] = nombre_comuna(g["comuna"])
    if g["id"].isna().any() or g["id"].duplicated().any():
        raise ErrorControl("hay identificadores vacíos o repetidos")

    # Manzanas dibujadas que no están en la base censal: traen ceros, pero no son datos.
    medidas = [*CONTEOS, "escolaridad_18", PERSONAS_HOGAR]
    g[medidas] = g[medidas].astype("Float64")
    g["con_datos"] = g["mz_base_censo"].eq(1)
    g.loc[~g["con_datos"], medidas] = pd.NA

    malas = ~g.geometry.is_valid
    g.loc[malas, "geometry"] = g.loc[malas, "geometry"].make_valid()
    return g


def leer_zonas() -> gpd.GeoDataFrame:
    """Zonas censales urbanas y aldeas, con los totales que publica el INE para cada una."""
    capas = []
    for nombre, tipo, codigo in (("Zonal", "zona", "ID_ZONA"), ("Aldeas", "aldea", "ID_ENTIDAD")):
        columnas = [codigo, "CUT", "COMUNA", "ENTIDAD", "prom_escolaridad18", *CONTEOS, "SHAPE"]
        g = gpd.read_parquet(capa_censal(nombre), columns=columnas).rename_geometry("geometry")
        g["tipo"] = tipo
        g["id"] = g.pop(codigo).astype("Int64").astype("string")
        capas.append(g)
    g = pd.concat(capas, ignore_index=True)
    g = g.rename(columns={
        "CUT": "cut", "COMUNA": "comuna", "ENTIDAD": "entidad",
        "prom_escolaridad18": "escolaridad_18",
    })
    if g["id"].duplicated().any():
        raise ErrorControl("hay zonas repetidas")
    g["comuna"] = nombre_comuna(g["comuna"])
    g[[*CONTEOS, "escolaridad_18"]] = g[[*CONTEOS, "escolaridad_18"]].astype("Float64")
    g["escolaridad_18"] = g["escolaridad_18"].where(g["n_per"] > 0)
    malas = ~g.geometry.is_valid
    g.loc[malas, "geometry"] = g.loc[malas, "geometry"].make_valid()
    return agregar_porcentajes(g)


def leer_tabla() -> pd.DataFrame:
    """Base manzana-entidad en csv, que incluye los contenedores comunales."""
    rutas = list(CRUDOS.glob("base_manzana_entidad_cpv24/*.csv"))
    if len(rutas) != 1:
        raise ErrorControl("falta la base manzana-entidad; corre antes scripts/descargar_datos.py")
    usar = ["CONTENEDOR_COMUNAL", "COD_REGION", "CUT", "COMUNA", "MANZENT", ESCOLARIDAD, *CONTEOS]
    t = pd.read_csv(rutas[0], sep=";", dtype="string", usecols=usar, encoding="utf-8-sig")
    t = t[t["COD_REGION"] == str(REGION)].reset_index(drop=True)
    t[[ESCOLARIDAD, *CONTEOS]] = t[[ESCOLARIDAD, *CONTEOS]].apply(a_numero)
    t["CUT"] = t["CUT"].astype(int)
    return t


def controlar(g: pd.DataFrame, t: pd.DataFrame, oficial: dict) -> dict:
    """Cuadra mapa + contenedores comunales con la tabla y con el total publicado."""
    en_mapa = t[t["CONTENEDOR_COMUNAL"] != "1"].set_index("MANZENT")
    fuera = t[t["CONTENEDOR_COMUNAL"] == "1"]
    con = g[g["con_datos"]].set_index("id")
    if set(con.index) != set(en_mapa.index):
        raise ErrorControl("el mapa y la base csv no tienen las mismas unidades")
    if g["cut"].nunique() != oficial["comunas"]:
        raise ErrorControl(f"se esperaban {oficial['comunas']} comunas y hay {g['cut'].nunique()}")

    informe = {}
    for v in TOTALES:
        if not (con[v].sort_index() == en_mapa[v].sort_index()).fillna(False).all():
            raise ErrorControl(f"{v}: difiere entre el mapa y la base csv")
        mapa, resto = int(con[v].sum()), int(fuera[v].sum())
        informe[v] = {
            "oficial": oficial[v],
            "en_mapa": mapa,
            "sin_manzana": resto,
            "diferencia": mapa + resto - oficial[v],
            "pct_en_mapa": round(100 * mapa / oficial[v], 2),
        }
        if informe[v]["diferencia"]:
            raise ErrorControl(f"{v}: suma {mapa + resto} y el INE publica {oficial[v]}")
    return informe


def revisar_rangos(df: pd.DataFrame) -> None:
    for c in PORCENTAJES:
        v = df[c].dropna()
        if ((v < 0) | (v > 100)).any():
            raise ErrorControl(f"{c}: {((v < 0) | (v > 100)).sum()} valores fuera de 0-100")


def escolaridad_media(t: pd.DataFrame) -> float:
    """Promedio ponderado por adultos (aproximado: el INE redondea cada unidad a 0,1)."""
    adultos = suma(t, ADULTOS)
    ok = adultos.notna() & (adultos > 0) & t[ESCOLARIDAD].notna()
    return round(float((t[ESCOLARIDAD] * adultos)[ok].sum() / adultos[ok].sum()), 1)


def resumir_comunas(t: pd.DataFrame) -> pd.DataFrame:
    """Suma toda la comuna, incluidas las personas sin manzana asignada.

    La última fila (CUT igual al código de región) es el total regional.
    """
    t = pd.concat([t, t.assign(CUT=REGION, COMUNA="Región")], ignore_index=True)
    grupos = t.groupby("CUT")
    filas = grupos[CONTEOS].sum(min_count=1)
    # Los suprimidos no se pueden sumar: se informa cuántas unidades afectan.
    filas["unidades_con_supresion"] = t[CONTEOS].isna().any(axis=1).groupby(t["CUT"]).sum()
    filas["escolaridad_18"] = pd.Series({c: escolaridad_media(x) for c, x in grupos})
    filas.insert(0, "comuna", nombre_comuna(grupos["COMUNA"].first()))
    filas = agregar_porcentajes(filas).sort_values("n_per")
    return filas[
        ["comuna", *TOTALES, "escolaridad_18", *PORCENTAJES, "unidades_con_supresion"]
    ]


def main() -> int:
    elegir_region("Limpia el Censo 2024 de una región.")
    oficial = regiones()[str(REGION)]
    try:
        g, zonas, t = leer_unidades(), leer_zonas(), leer_tabla()
        informe = controlar(g, t, oficial)
        g = agregar_porcentajes(g)
        revisar_rangos(g)
        revisar_rangos(zonas)
        comunas = resumir_comunas(t)
        revisar_rangos(comunas)
    except ErrorControl as e:
        print(f"ERROR de control: {e}", file=sys.stderr)
        return 1

    hectareas = superficie(g)
    g["hectareas"] = hectareas.round(4)
    g["densidad_hab_ha"] = (g["n_per"] / hectareas).round(1)
    g["escolaridad_18"] = g["escolaridad_18"].where(g["n_per"] > 0)
    g["pocos_hogares"] = g["con_datos"] & (g["n_hog"] < POCOS_HOGARES).fillna(False)
    g["personas_colectivas"] = personas_colectivas(g)
    g["recinto_colectivo"] = es_colectiva(g)
    g = g[[
        *IDENTIFICADORES, "con_datos", "pocos_hogares", "personas_colectivas",
        "recinto_colectivo", *TOTALES, "hectareas",
        "densidad_hab_ha", "escolaridad_18", *PORCENTAJES, "geometry",
    ]].to_crs(4326)

    SALIDA.mkdir(parents=True, exist_ok=True)
    g.to_parquet(procesado("unidades.parquet"), compression="zstd")
    zonas[[
        "id", "tipo", "cut", "comuna", "entidad", "n_per", "n_hog", "escolaridad_18",
        *PORCENTAJES, "geometry",
    ]].to_crs(4326).to_parquet(procesado("zonas.parquet"), compression="zstd")
    comunas.to_csv(procesado("comunas.csv"), encoding="utf-8-sig")
    procesado("control.json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    con = g[g["con_datos"]]
    print(f"{oficial['nombre']}: {len(g):,} unidades, {len(con):,} con datos censales")
    for v, r in informe.items():
        print(f"  {v:13} oficial {r['oficial']:>9,}  en mapa {r['pct_en_mapa']:.2f} %  "
              f"diferencia {r['diferencia']}")
    print(f"  Unidades con menos de {POCOS_HOGARES} hogares: {int(con['pocos_hogares'].sum()):,}")
    print(f"Archivos en {SALIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
