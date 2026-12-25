# Datos limpios de la Región Metropolitana

`scripts/limpiar_censo.py` genera `rm_unidades.parquet` y `rm_zonas.parquet` (GeoParquet, EPSG:4326), `rm_comunas.csv` y `rm_control.json`.

## Cuadratura con el INE

| Total | INE | En el mapa | Sin manzana asignada | Diferencia |
|---|---:|---:|---:|---:|
| Personas | 7.400.741 | 7.291.744 | 108.997 | 0 |
| Hogares | 2.599.621 | 2.557.483 | 42.138 | 0 |
| Viviendas particulares | 2.763.387 | 2.721.369 | 42.018 | 0 |
| Viviendas particulares ocupadas | 2.619.563 | 2.577.833 | 41.730 | 0 |

El INE asigna a un «contenedor comunal» los registros que no pudo ubicar en una manzana. No se pueden dibujar, pero sí se suman en `rm_comunas.csv`.

## Variables

| Variable | Definición |
|---|---|
| `id` | Código de manzana o entidad (MANZENT), como texto |
| `tipo` | `manzana` o `entidad_rural` |
| `con_datos` | Falso si la manzana está dibujada, pero no en la base censal |
| `pocos_hogares` | Menos de 10 hogares: sus porcentajes son inestables |
| `densidad_hab_ha` | Personas por hectárea (superficie medida en UTM 19S) |
| `escolaridad_18` | Promedio de años de escolaridad, 18 años o más |
| `pct_terciaria` | Personas con educación terciaria o más / personas de 18 años o más |
| `pct_directivos_profesionales` | Ocupados CIUO 1 y 2 / ocupados con CIUO declarada |
| `pct_internet_fija` | Hogares con internet fija / hogares |
| `pct_hacinamiento` | Viviendas hacinadas / viviendas ocupadas con moradores presentes |
| `pct_departamentos` | Departamentos / viviendas ocupadas con moradores presentes |
| `pct_arriendo` | Hogares que arriendan, con o sin contrato / hogares |
| `pct_60_mas` | Personas de 60 años o más / personas |

## Decisiones

- **Suprimido no es cero.** El INE oculta algunos valores con `*`. Quedan nulos, y también todo porcentaje que dependa de ellos.
- **Manzanas sin base censal.** Hay 16.352 manzanas que traen ceros en la cartografía, pero no figuran en la base. Quedan sin dato.
- **Inmigrantes queda fuera.** Está suprimido en 11.929 de las 50.362 manzanas con hogares (24 %), y mostrarlo sesgaría el mapa.
- **Pocos hogares.** La mediana es de 27 hogares por manzana. Las unidades con menos de 10 se marcan, no se borran.
- **Unidades agrupadas.** El INE junta manzanas con 1 a 3 viviendas ocupadas con otras cercanas, así que un polígono puede tener partes separadas.
- **Resumen comunal.** Hay 16 unidades con algún conteo suprimido, que no se puede sumar. El efecto en los porcentajes comunales es mínimo.
- **Promedios comunales de escolaridad.** Se ponderan por adultos a partir de promedios por manzana redondeados a 0,1, así que son aproximados.
- **Cortes de color.** Dejan una cantidad parecida de hogares por color y se redondean. Son los mismos para zonas y manzanas.
