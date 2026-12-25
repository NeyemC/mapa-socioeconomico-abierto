# Mapa socioeconómico abierto

Mapa socioeconómico reproducible de Chile, hecho solo con datos públicos. Parte con un piloto de la Región Metropolitana.

**Estado:** etapa 1, descarga de datos. Todavía no hay mapa ni estimaciones.

## Descargar los datos

Necesitas Python 3.11 o superior. No hay que instalar nada más. En Windows, usa `python` en vez de `python3`.

```bash
git clone https://github.com/NeyemC/mapa-socioeconomico-abierto.git
cd mapa-socioeconomico-abierto
python3 scripts/descargar_datos.py
```

Son unos 136 MB, que quedan en `data/raw/`. El script verifica cada archivo, no repite lo que ya bajaste y registra fecha y huella SHA-256 en `data/raw/manifiesto.json`.

| Opción | Qué hace |
|---|---|
| `--listar` | Muestra el catálogo sin descargar |
| `--grupo censo` | Baja solo el Censo (o `casen`) |
| `--solo CLAVE` | Baja fuentes específicas |
| `--forzar` | Vuelve a descargar todo |

Los enlaces están en [`fuentes.toml`](fuentes.toml).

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
pip install pytest
pytest
```

## Licencia

Código bajo [MIT](LICENSE). Los datos conservan las licencias de sus fuentes: ver [`docs/licencias.md`](docs/licencias.md).
