"""Pruebas de la clasificación y la calibración, con datos inventados."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import estimar_gse as e

M = e.leer_matriz()


def test_extremos_y_ejemplos_del_manual():
    r = e.asignar_gse([1, 5, 3], [1, 6, 1], [100_000, 3_000_000, 600_000], [1, 1, 1], M, 1.0)
    assert [e.GRUPOS[i] for i in r] == ["E", "AB", "C3"]


def test_tamano_del_hogar_e_inflacion_cambian_el_tramo():
    solo = e.asignar_gse([5], [6], [2_700_000], [1], M, 1.0)[0]
    familia = e.asignar_gse([5], [6], [2_700_000], [6], M, 1.0)[0]
    ajustado = e.asignar_gse([5], [6], [2_700_000], [1], M, e.IPC)[0]
    assert familia < ajustado < solo


def test_sin_educacion_no_se_clasifica():
    assert e.asignar_gse([0], [3], [500_000], [2], M, 1.0)[0] == -1


def test_matriz_nunca_baja_al_subir_educacion_ocupacion_o_ingreso():
    assert all((np.diff(M, axis=eje) >= 0).all() for eje in range(3))


def test_calibrar_llega_al_total_regional():
    p = np.random.default_rng(1).dirichlet(np.ones(7), 50)
    hogares, objetivo = np.arange(1, 51.0), np.array([4, 20, 28, 17, 11, 15, 5]) / 100
    q = e.calibrar(p, hogares, objetivo)
    assert np.allclose(q.sum(1), 1)
    assert np.allclose((q * hogares[:, None]).sum(0) / hogares.sum(), objetivo, atol=1e-4)


def test_educacion_y_ocupacion_de_casen():
    d = pd.DataFrame({"educc": [6, 6, 4, 0], "e6a": [12, 13, 9, 1], "activ": [1, 1, 3, 1],
                      "oficio1_08": [3, 0, np.nan, 9], "oficio4_08": [3110, 110, np.nan, 9110]})
    r = e.clasificar_personas(d)
    assert r["edu"].tolist() == [4, 5, 3, 1]
    assert r["ocu"].tolist() == [5, 6, 3, 1]
