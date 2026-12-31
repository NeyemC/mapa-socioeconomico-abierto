"""Pruebas con datos inventados: no necesitan las bases del INE."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import limpiar_censo as l


def test_suprimido_queda_nulo_y_no_cero():
    r = l.a_numero(pd.Series(["*", "", "0", "11,7"]))
    assert r.isna().tolist() == [True, True, False, False]
    assert r[3] == 11.7


def test_porcentajes_con_supresion_y_sin_hogares():
    df = pd.DataFrame({c: [10.0, 0.0, 10.0] for c in l.CONTEOS}).astype("Float64")
    df["n_serv_internet_fija"] = pd.array([5, 0, None], dtype="Float64")
    r = l.agregar_porcentajes(df)["pct_internet_fija"]
    assert r[0] == 50
    assert r.isna().tolist() == [False, True, True]


def test_rechaza_porcentaje_imposible():
    df = pd.DataFrame({c: [120.0] for c in l.PORCENTAJES})
    with pytest.raises(l.ErrorControl):
        l.revisar_rangos(df)


def datos_control(total=30):
    g = pd.DataFrame({"id": ["1", "2"], "cut": [13101, 13101], "con_datos": [True, True]})
    t = pd.DataFrame({"CONTENEDOR_COMUNAL": ["0", "0", "1"], "MANZENT": ["2", "1", "9"]})
    for v in l.TOTALES:
        g[v] = pd.array([10, 15], dtype="Float64")
        t[v] = pd.array([15, 10, 5], dtype="Float64")
    return g, t, {"comunas": 1, **{v: total for v in l.TOTALES}}


def test_control_cuadra_con_contenedor_comunal():
    r = l.controlar(*datos_control())
    assert r["n_per"]["sin_manzana"] == 5 and r["n_per"]["diferencia"] == 0


def test_control_falla_si_no_cuadra():
    with pytest.raises(l.ErrorControl):
        l.controlar(*datos_control(total=31))


def test_recinto_colectivo_no_cuenta_como_hogares():
    df = pd.DataFrame({"n_per": [482.0, 100.0, 110.0, 0.0], "n_hog": [5.0, 33.0, 33.0, 0.0],
                       "prom_per_hog": [3.0, 3.0, 3.0, None]}).astype("Float64")
    assert l.personas_colectivas(df)[:3].tolist() == [467, 0, 11]
    assert l.es_colectiva(df).tolist() == [True, False, False, False]


def test_elegir_region(monkeypatch):
    monkeypatch.setattr(l, "REGION", 13)
    l.elegir_region("", ["--region", "1"])
    assert l.procesado("gse.parquet").name == "r01_gse.parquet"
    with pytest.raises(SystemExit):
        l.elegir_region("", ["--region", "99"])


def test_nombre_comuna():
    r = l.nombre_comuna(pd.Series(["ISLA DE MAIPO", "ÑUÑOA", "VIÑA DEL MAR", "SAN PEDRO DE LA PAZ", "LA UNIÓN"]))
    assert r.tolist() == ["Isla de Maipo", "Ñuñoa", "Viña del Mar", "San Pedro de la Paz", "La Unión"]
