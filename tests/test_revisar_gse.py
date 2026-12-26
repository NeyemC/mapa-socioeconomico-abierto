"""Pruebas con datos inventados."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import revisar_gse as r


def test_marca_una_carcel_mal_estimada_y_no_un_contraste_real():
    n = 30
    d = pd.DataFrame({"n_per": 90.0, "n_hog": 30.0, "personas_colectivas": 0.0,
                      "escolaridad_18": 10.0, "abc1": 5.0}, index=[str(i) for i in range(n)])
    d.loc["3", ["n_per", "n_hog", "abc1"]] = [482, 5, 100]  # como la manzana 37 de Iquique
    d.loc["9", ["escolaridad_18", "abc1"]] = [16.5, 88]  # condominio entre vecinas más pobres
    xy = np.c_[np.arange(n) * 50.0, np.zeros(n)]
    marcadas = r.revisar(d, xy)
    assert marcadas.index.tolist() == ["3"]
    assert marcadas.loc["3", "motivo"] == "personas por hogar; escolaridad; vecinas"
