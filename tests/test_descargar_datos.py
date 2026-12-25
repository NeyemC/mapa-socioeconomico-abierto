"""Pruebas con un servidor local: no descargan nada de internet."""
import http.server
import io
import json
import sys
import threading
import tomllib
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import descargar_datos as d


def hacer_zip(nombre="a/datos.csv"):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(nombre, "x,y\n1,2\n")
    return b.getvalue()


@pytest.fixture
def servidor():
    estado = {"pedidos": [], "inestable": 0}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            estado["pedidos"].append(self.path)
            codigo, cuerpo, largo = 200, hacer_zip(), None
            if self.path == "/html.zip":
                cuerpo = b"<!DOCTYPE html><p>fila de espera</p>"
            elif self.path == "/corto.zip":
                largo = len(cuerpo) + 50
            elif self.path == "/404.zip":
                codigo = 404
            elif self.path == "/inestable.zip" and estado["inestable"] < 1:
                estado["inestable"] += 1
                codigo = 503
            self.send_response(codigo)
            self.send_header("Content-Length", str(largo or len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *a):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    estado["url"] = f"http://127.0.0.1:{s.server_port}"
    yield estado
    s.shutdown()


def correr(tmp_path, servidor, ruta, *extra):
    cat = tmp_path / "f.toml"
    cat.write_text(
        f'[uno]\ngrupo="censo"\ndescripcion="Uno"\nurl="{servidor["url"]}{ruta}"\n'
        'archivo="uno.zip"\nmb=1\nextraer=true\n',
        encoding="utf-8",
    )
    return d.main(["--catalogo", str(cat), "--destino", str(tmp_path / "raw"), *extra])


@pytest.fixture(autouse=True)
def sin_espera(monkeypatch):
    monkeypatch.setattr(d.time, "sleep", lambda s: None)


def test_descarga_extrae_y_no_repite(tmp_path, servidor):
    assert correr(tmp_path, servidor, "/ok.zip") == 0
    assert (tmp_path / "raw/censo/uno/a/datos.csv").exists()
    assert "uno" in json.loads((tmp_path / "raw/manifiesto.json").read_text(encoding="utf-8"))
    assert correr(tmp_path, servidor, "/ok.zip") == 0
    assert len(servidor["pedidos"]) == 1
    assert correr(tmp_path, servidor, "/ok.zip", "--forzar") == 0
    assert len(servidor["pedidos"]) == 2


def test_repara_archivo_alterado(tmp_path, servidor):
    correr(tmp_path, servidor, "/ok.zip")
    (tmp_path / "raw/censo/uno.zip").write_bytes(b"x")
    assert correr(tmp_path, servidor, "/ok.zip") == 0
    assert len(servidor["pedidos"]) == 2


@pytest.mark.parametrize("ruta", ["/html.zip", "/corto.zip", "/404.zip"])
def test_rechaza_respuestas_malas(tmp_path, servidor, ruta):
    assert correr(tmp_path, servidor, ruta) == 1
    assert not list((tmp_path / "raw/censo").iterdir())


def test_404_no_reintenta_y_503_si(tmp_path, servidor):
    correr(tmp_path, servidor, "/404.zip")
    assert len(servidor["pedidos"]) == 1
    assert correr(tmp_path, servidor, "/inestable.zip") == 0


def test_zip_con_ruta_insegura(tmp_path):
    z = tmp_path / "malo.zip"
    z.write_bytes(hacer_zip("../fuera.txt"))
    with pytest.raises(d.ErrorDescarga):
        d.extraer(z, tmp_path / "x")


def test_catalogo_real_bien_formado():
    fuentes = tomllib.loads(d.CATALOGO.read_text(encoding="utf-8"))
    archivos = [f["archivo"] for f in fuentes.values()]
    assert len(archivos) == len(set(archivos))
    for f in fuentes.values():
        assert f["url"].startswith("https://") and f["grupo"] in {"censo", "casen"}
