"""Pruebas del índice NSE con repartos inventados."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import estimar_gse as e


def test_indice_va_de_cero_a_cien_y_usa_todo_el_reparto():
    todos_e, todos_ab, todos_c2 = np.eye(7)[[0, 6, 3]]
    mitad = (todos_e + todos_ab) / 2
    puntos = e.puntos(np.array([todos_e, todos_ab, todos_c2, mitad]), "nse")
    np.testing.assert_allclose(puntos, [0, 100, 50, 50])


def test_abc1_y_de_siguen_en_porcentaje():
    p = np.array([[0.1, 0.2, 0.3, 0.1, 0.1, 0.1, 0.1]])
    np.testing.assert_allclose(e.puntos(p, "abc1"), 30)
    np.testing.assert_allclose(e.puntos(p, "de"), 30)
