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


def test_regiones_publicadas_calzan_con_el_script():
    regiones = json.loads((m.SITIO / "regiones.json").read_text(encoding="utf-8"))
    assert {str(r["region"]) for r in regiones} == set(m.l.regiones())
    regiones = [r for r in regiones if "isla" not in r]
    assert [r["region"] for r in regiones] == m.DE_NORTE_A_SUR
    cortes = []
    for r in regiones:
        carpeta = m.SITIO / f"r{r['region']:02d}"
        datos = json.loads((carpeta / "capas.json").read_text(encoding="utf-8"))
        assert datos["region"] == r["region"]
        assert set(datos["capas"]) == set(m.CAPAS) | set(m.ESTIMADAS)
        cortes.append({k: c["cortes"] for k, c in datos["capas"].items()})
        # Cada código se guarda como comuna + resto, con 4 o 5 dígitos de comuna.
        codigos = json.loads((carpeta / "codigos.json").read_text(encoding="utf-8"))
        largo = 13 if r["region"] < 10 else 14
        assert all(len(c + x) in (largo, largo - 4, len(c) + 2) for c, d in codigos.items() for x in d)
    assert all(c == cortes[0] for c in cortes)  # un color significa lo mismo en todas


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
