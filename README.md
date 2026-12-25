# Mapa socioeconómico abierto

Mapa socioeconómico reproducible de Chile, hecho solo con datos públicos. Parte con un piloto de la Región Metropolitana.

**Estado:** etapa 2, mapa básico de la Región Metropolitana con seis indicadores observados. Todavía no hay estimaciones de nivel socioeconómico.

## Ver el mapa

Los datos del mapa ya vienen en `sitio/datos/`, así que no necesitas descargar el Censo:

```bash
python3 -m http.server 8000 -d sitio
```

Abre <http://localhost:8000>. No funciona abriendo `index.html` con doble clic.

## Descargar los datos

Necesitas Python 3.11 o superior. No hay que instalar nada más. En Windows, usa `python` en vez de `python3`.

```bash
git clone https://github.com/NeyemC/mapa-socioeconomico-abierto.git
cd mapa-socioeconomico-abierto
python3 scripts/descargar_datos.py
```

Son unos 183 MB, que quedan en `data/raw/`. El script verifica cada archivo, no repite lo que ya bajaste y registra fecha y huella SHA-256 en `data/raw/manifiesto.json`.

| Opción | Qué hace |
|---|---|
| `--listar` | Muestra el catálogo sin descargar |
| `--grupo censo` | Baja solo el Censo (o `casen`) |
| `--solo CLAVE` | Baja fuentes específicas |
| `--forzar` | Vuelve a descargar todo |

Los enlaces están en [`fuentes.toml`](fuentes.toml).

## Limpiar el Censo

Este paso usa GeoPandas, así que conviene un entorno virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate      # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 scripts/limpiar_censo.py
```

Los resultados quedan en `data/processed/`: la capa de manzanas y entidades rurales, un resumen por comuna y la cuadratura con el INE. Si los totales no calzan con [`controles.toml`](controles.toml), el script se detiene. Las variables están en [`docs/datos.md`](docs/datos.md).

## Regenerar el mapa

```bash
python3 scripts/generar_mapa.py
```

Lee `data/processed/` y actualiza `sitio/datos/`. De lejos se ven zonas censales y, desde el zoom 12, manzanas.

## Plan del piloto

1. **Datos:** descargar y limpiar el Censo de la RM, y cuadrar los totales con los del INE.
2. **Mapa básico:** publicar 5 o 6 capas observadas.
3. **Modelo:** construir un índice propio con Casen y su incertidumbre. Se publica solo si supera a un mapa simple de escolaridad.
4. **Versión 1.0:** documentar método y límites, y lograr que alguien externo la reproduzca.

## Límites conocidos

- El Censo no pregunta ingresos: cualquier nivel socioeconómico por manzana será una estimación.
- Casen no está diseñada para representar comunas, y el Ministerio no recomienda estimaciones a ese nivel.

## Antecedentes

[Mapa Socioeconómico de Chile 2026](https://www.feedbackresearch.cl/mapa-socioeconmico-de-chile-2026), de Feedback Research. Este proyecto es independiente y no usa su código ni sus datos.

## Pruebas

```bash
pip install pytest -r requirements.txt
pytest
```

## Licencia

Código bajo [MIT](LICENSE). Los datos de `sitio/datos/` derivan del Censo y se comparten con [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es). Las fuentes originales conservan sus licencias: ver [`docs/licencias.md`](docs/licencias.md).
