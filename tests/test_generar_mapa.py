"""Pruebas con datos inventados."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import generar_mapa as m


def test_cortes_crecientes_aunque_se_repitan_valores():
    df = pd.DataFrame({"n_hog": [20.0] * 100, "x": [0.0] * 90 + list(range(1, 11))})
    c = m.cortes(df, "x", 1)
    assert len(c) == m.CLASES - 1
    assert all(b > a for a, b in zip(c, c[1:]))


def test_cortes_ignoran_manzanas_con_pocos_hogares():
    df = pd.DataFrame({"n_hog": [20.0] * 60 + [2.0] * 60, "x": list(range(60)) + [1000.0] * 60})
    assert max(m.cortes(df, "x", 5)) < 60


def test_cuantil_ponderado():
    r = m.cuantil_ponderado(np.array([1.0, 2.0]), np.array([9.0, 1.0]), np.array([0.5]))
    assert r[0] == 1


def test_capas_publicadas_calzan_con_el_script():
    datos = json.loads((m.SALIDA / "capas.json").read_text(encoding="utf-8"))
    assert set(datos["capas"]) == set(m.CAPAS) | set(m.ESTIMADAS)


def test_nombres_rurales_y_urbanos():
    g = pd.DataFrame({
        "tipo": ["entidad_rural", "entidad_rural", "manzana", "manzana", "entidad_rural"],
        "categoria": ["Caserío", "Indeterminada", "Aldea", "Ciudad", "Indeterminada"],
        "entidad": ["EL MANZANO DE LA PUNTA", "INDETERMINADA", "EL PARRÓN", "BUIN", "INDETERMINADA"],
        "localidad": ["X", "ISLA DE MAIPO", "ALTO JAHUEL", "BUIN", "INDETERMINADA"],
    })
    r = m.nombres(g)
    assert r[:3].tolist() == ["El Manzano de la Punta", "Sector Isla de Maipo", "El Parrón"]
    assert pd.isna(r[3]) and r[4] == "Entidad sin nombre"
