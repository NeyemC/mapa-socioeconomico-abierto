#!/usr/bin/env python3
"""Descarga los datos públicos del proyecto desde sus fuentes oficiales.

Uso:
    python3 scripts/descargar_datos.py                 # todo (unos 136 MB)
    python3 scripts/descargar_datos.py --listar        # solo muestra el catálogo
    python3 scripts/descargar_datos.py --grupo censo   # solo Censo (o casen)
    python3 scripts/descargar_datos.py --solo censo_manzana
    python3 scripts/descargar_datos.py --forzar        # vuelve a bajar todo

Solo usa la biblioteca estándar (Python 3.11 o superior).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import tomllib
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO = RAIZ / "fuentes.toml"
DESTINO = RAIZ / "data" / "raw"
BLOQUE = 1024 * 1024
FIRMAS = {".zip": b"PK", ".xlsx": b"PK", ".pdf": b"%PDF"}


class ErrorDescarga(Exception):
    """La descarga falló o el archivo recibido no es válido."""


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        while bloque := f.read(BLOQUE):
            h.update(bloque)
    return h.hexdigest()


def validar(ruta: Path, extension: str) -> None:
    """Detecta archivos vacíos, dañados o páginas de error guardadas como datos."""
    with ruta.open("rb") as f:
        inicio = f.read(512)
    if not inicio:
        raise ErrorDescarga("el archivo llegó vacío")
    if inicio.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        raise ErrorDescarga("el servidor devolvió una página web, no los datos")
    firma = FIRMAS.get(extension)
    if firma and not inicio.startswith(firma):
        raise ErrorDescarga(f"el contenido no corresponde a un archivo {extension}")
    if extension == ".zip":
        try:
            with zipfile.ZipFile(ruta) as z:
                danado = z.testzip()
        except zipfile.BadZipFile as e:
            raise ErrorDescarga("el zip está dañado") from e
        if danado:
            raise ErrorDescarga(f"el zip está dañado en {danado}")


def descargar(url: str, destino: Path, intentos: int = 3, espera: float = 3) -> None:
    """Baja a un archivo .part y lo renombra solo si está completo y es válido."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".part")
    pedido = urllib.request.Request(
        url, headers={"User-Agent": "mapa-socioeconomico-abierto/0.1"}
    )
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(pedido, timeout=60) as r, parcial.open("wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                recibido = 0
                while bloque := r.read(BLOQUE):
                    f.write(bloque)
                    recibido += len(bloque)
                    if total and sys.stdout.isatty():
                        print(f"\r    {recibido / total:4.0%}", end="", flush=True)
            if sys.stdout.isatty():
                print("\r        \r", end="")
            if total and recibido != total:
                raise ErrorDescarga(f"incompleta: {recibido} de {total} bytes")
            validar(parcial, destino.suffix.lower())
            parcial.replace(destino)
            return
        except (OSError, ErrorDescarga) as e:
            parcial.unlink(missing_ok=True)
            # Un 4xx (salvo 408 y 429) no se arregla reintentando.
            definitivo = (
                isinstance(e, urllib.error.HTTPError)
                and 400 <= e.code < 500
                and e.code not in (408, 429)
            )
            if definitivo or intento == intentos:
                raise ErrorDescarga(str(e)) from e
            print(f"    intento {intento} falló ({e}); reintentando")
            time.sleep(espera * intento)


def extraer(ruta_zip: Path, carpeta: Path) -> int:
    """Extrae el zip y rechaza rutas que salgan de la carpeta de destino."""
    base = carpeta.resolve()
    with zipfile.ZipFile(ruta_zip) as z:
        for nombre in z.namelist():
            if not (base / nombre).resolve().is_relative_to(base):
                raise ErrorDescarga(f"ruta insegura dentro del zip: {nombre}")
        z.extractall(base)
        return sum(not i.is_dir() for i in z.infolist())


def procesar(clave: str, fuente: dict, destino: Path, manifiesto: dict, forzar: bool) -> None:
    ruta = destino / fuente["grupo"] / fuente["archivo"]
    previo = manifiesto.get(clave)
    vigente = (
        not forzar
        and ruta.exists()
        and previo is not None
        and previo["url"] == fuente["url"]
        and previo["sha256"] == sha256(ruta)
    )
    if vigente:
        print("    ya estaba descargado")
    else:
        descargar(fuente["url"], ruta)
        huella = sha256(ruta)
        if previo and previo["sha256"] != huella:
            print("    AVISO: el contenido cambió respecto de la descarga anterior")
        manifiesto[clave] = {
            "url": fuente["url"],
            "archivo": ruta.relative_to(destino).as_posix(),
            "bytes": ruta.stat().st_size,
            "sha256": huella,
            "descargado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        print(f"    listo: {ruta.stat().st_size / 1e6:.1f} MB")
    if fuente.get("extraer"):
        carpeta = ruta.with_suffix("")
        if not vigente or not carpeta.exists():
            print(f"    extraídos {extraer(ruta, carpeta)} archivos en {carpeta.name}/")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Descarga los datos públicos del proyecto.")
    p.add_argument("--listar", action="store_true", help="muestra el catálogo y termina")
    p.add_argument("--grupo", choices=["censo", "casen"], help="baja solo un grupo")
    p.add_argument("--solo", nargs="+", metavar="CLAVE", help="baja solo estas fuentes")
    p.add_argument("--forzar", action="store_true", help="vuelve a bajar aunque ya exista")
    p.add_argument("--catalogo", type=Path, default=CATALOGO, help=argparse.SUPPRESS)
    p.add_argument("--destino", type=Path, default=DESTINO, help="carpeta de destino")
    a = p.parse_args(argv)

    fuentes = tomllib.loads(a.catalogo.read_text(encoding="utf-8"))
    if a.solo and (malas := set(a.solo) - set(fuentes)):
        p.error(f"claves desconocidas: {', '.join(sorted(malas))} (usa --listar)")
    elegidas = {
        k: f
        for k, f in fuentes.items()
        if (not a.grupo or f["grupo"] == a.grupo) and (not a.solo or k in a.solo)
    }
    if not elegidas:
        p.error("ninguna fuente coincide con esos filtros")
    total = sum(f["mb"] for f in elegidas.values())

    if a.listar:
        for k, f in elegidas.items():
            print(f"{k:28} {f['mb']:7.1f} MB  {f['descripcion']}")
        print(f"{'Total':28} {total:7.1f} MB")
        return 0

    ruta_man = a.destino / "manifiesto.json"
    manifiesto = json.loads(ruta_man.read_text(encoding="utf-8")) if ruta_man.exists() else {}
    a.destino.mkdir(parents=True, exist_ok=True)
    print(f"{len(elegidas)} fuentes, unos {total:.0f} MB, en {a.destino}")
    fallas = []
    for n, (k, f) in enumerate(elegidas.items(), 1):
        print(f"[{n}/{len(elegidas)}] {f['descripcion']}")
        try:
            procesar(k, f, a.destino, manifiesto, a.forzar)
        except (OSError, ErrorDescarga) as e:
            print(f"    ERROR: {e}")
            fallas.append(k)
        ruta_man.write_text(
            json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    if fallas:
        print(f"\nFallaron {len(fallas)}. Reintenta con: --solo {' '.join(fallas)}")
        return 1
    print("\nTodo descargado y verificado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
