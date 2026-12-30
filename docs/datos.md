# Datos

Los scripts trabajan con una región a la vez (`--region`, 13 si no se indica). Los archivos llevan su número: `r13_` para la Región Metropolitana, `r01_` para Tarapacá, `r05_` para Valparaíso, `r08_` para Biobío, `r09_` para La Araucanía y `r11_` para Aysén.

## Datos limpios del Censo

`scripts/limpiar_censo.py` genera `rNN_unidades.parquet` y `rNN_zonas.parquet` (GeoParquet, EPSG:4326), `rNN_comunas.csv` y `rNN_control.json`.

### Cuadratura con el INE

| Región Metropolitana | INE | En el mapa | Sin manzana asignada | Diferencia |
|---|---:|---:|---:|---:|
| Personas | 7.400.741 | 7.291.744 | 108.997 | 0 |
| Hogares | 2.599.621 | 2.557.483 | 42.138 | 0 |
| Viviendas particulares | 2.763.387 | 2.721.369 | 42.018 | 0 |
| Viviendas particulares ocupadas | 2.619.563 | 2.577.833 | 41.730 | 0 |

| Tarapacá | INE | En el mapa | Sin manzana asignada | Diferencia |
|---|---:|---:|---:|---:|
| Personas | 369.806 | 358.910 | 10.896 | 0 |
| Hogares | 121.511 | 117.717 | 3.794 | 0 |
| Viviendas particulares | 143.175 | 139.405 | 3.770 | 0 |
| Viviendas particulares ocupadas | 122.072 | 118.328 | 3.744 | 0 |

| Aysén | INE | En el mapa | Sin manzana asignada | Diferencia |
|---|---:|---:|---:|---:|
| Personas | 100.745 | 98.351 | 2.394 | 0 |
| Hogares | 39.964 | 39.084 | 880 | 0 |
| Viviendas particulares | 52.208 | 51.330 | 878 | 0 |
| Viviendas particulares ocupadas | 42.610 | 41.732 | 878 | 0 |

En Aysén, los límites comunales se dibujan con menos detalle y sin los islotes de menos de 0,25 km², porque los canales tienen casi 10.000 islas. Las manzanas y entidades no cambian.

| Valparaíso | INE | En el mapa | Sin manzana asignada | Diferencia |
|---|---:|---:|---:|---:|
| Personas | 1.896.053 | 1.866.910 | 29.143 | 0 |
| Hogares | 701.072 | 690.046 | 11.026 | 0 |
| Viviendas particulares | 913.524 | 902.542 | 10.982 | 0 |
| Viviendas particulares ocupadas | 729.193 | 718.254 | 10.939 | 0 |

| Biobío | INE | En el mapa | Sin manzana asignada | Diferencia |
|---|---:|---:|---:|---:|
| Personas | 1.613.059 | 1.606.060 | 6.999 | 0 |
| Hogares | 579.170 | 576.625 | 2.545 | 0 |
| Viviendas particulares | 660.465 | 657.936 | 2.529 | 0 |
| Viviendas particulares ocupadas | 585.187 | 582.662 | 2.525 | 0 |

| La Araucanía | INE | En el mapa | Sin manzana asignada | Diferencia |
|---|---:|---:|---:|---:|
| Personas | 1.010.423 | 1.003.546 | 6.877 | 0 |
| Hogares | 373.360 | 370.571 | 2.789 | 0 |
| Viviendas particulares | 480.958 | 478.128 | 2.830 | 0 |
| Viviendas particulares ocupadas | 392.995 | 390.180 | 2.815 | 0 |

En La Araucanía, 23.595 viviendas ocupadas (6 %) no tuvieron entrevista, por moradores ausentes u otras razones. Sus hogares no están en los datos.

El INE asigna a un «contenedor comunal» los registros que no pudo ubicar en una manzana. No se pueden dibujar, pero sí se suman en `rNN_comunas.csv`.

### Variables

| Variable | Definición |
|---|---|
| `id` | Código INE de manzana o entidad (MANZENT), como texto de 14 dígitos: comuna (5), distrito (2), área (1), zona o localidad (3) y manzana o entidad (3). En las aldeas, el cuarto tramo es el código de la entidad. En las regiones 1 a 9 tiene 13 dígitos, porque el INE omite el cero inicial de la comuna |
| `tipo` | `manzana` o `entidad_rural` |
| `con_datos` | Falso si la manzana está dibujada, pero no en la base censal |
| `personas_colectivas` | Personas que no viven en hogares: total de personas menos hogares por su tamaño promedio (aproximado, porque el INE redondea el promedio a 0,1) |
| `recinto_colectivo` | Verdadero si son 5 o más y superan el 20 % de las personas. No se estima el GSE |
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

### Decisiones

Las cifras de esta lista son de la Región Metropolitana, salvo que se indique otra cosa.

- **Suprimido no es cero.** El INE oculta algunos valores con `*`. Quedan nulos, y también todo porcentaje que dependa de ellos.
- **Manzanas sin base censal.** Hay 16.352 manzanas que traen ceros en la cartografía, pero no figuran en la base. Quedan sin dato.
- **Inmigrantes queda fuera.** Está suprimido en 11.929 de las 50.362 manzanas con hogares (24 %), y mostrarlo sesgaría el mapa.
- **Pocos hogares.** La mediana es de 27 hogares por manzana. Las unidades con menos de 10 se marcan, no se borran.
- **Unidades agrupadas.** El INE junta manzanas con 1 a 3 viviendas ocupadas con otras cercanas, así que un polígono puede tener partes separadas.
- **Resumen comunal.** Hay 16 unidades con algún conteo suprimido, que no se puede sumar. El efecto en los porcentajes comunales es mínimo.
- **Promedios comunales de escolaridad.** Se ponderan por adultos a partir de promedios por manzana redondeados a 0,1, así que son aproximados.
- **Cortes de color.** Dejan una cantidad parecida de hogares por color y se redondean. Se calculan con la Región Metropolitana y se usan en todas las regiones, para zonas y manzanas: un color siempre significa lo mismo. La excepción es D y E, con cortes fijos en 10, 20, 30, 45 y 65 %: con los de la Región Metropolitana, el 60 % de los hogares de La Araucanía quedaba en un solo color.
- **Terreno sin entidad.** En Tarapacá, la cartografía del INE deja 1.169 km² al oeste de Pozo Almonte sin asignar a ninguna entidad. No faltan hogares, porque los totales cuadran. Se ve como «sin dato».

## Estimaciones por grupo socioeconómico

`scripts/estimar_gse.py` genera `rNN_gse.parquet` y `rNN_gse_comunas.csv`. El método está en [`gse.md`](gse.md).

| Variable | Definición |
|---|---|
| `id`, `nivel` | Código INE y si la fila es una `manzana` (o entidad rural) o una `zona` (o aldea) |
| `gse_E` … `gse_AB` | % estimado de hogares en cada grupo |
| `probable` | Grupo con mayor porcentaje, de 0 (E) a 6 (AB) |
| `abc1`, `abc1_min`, `abc1_max` | % estimado de hogares AB, C1a y C1b, y su margen al 90 % |
| `de`, `de_min`, `de_max` | Lo mismo para D y E |

## Archivos del sitio

`scripts/generar_mapa.py` escribe en `sitio/datos/rNN/`:

| Archivo | Contenido |
|---|---|
| `zonas.pmtiles` | Zonas censales, aldeas y entidades rurales, para la vista lejana |
| `manzanas.pmtiles` | Manzanas y entidades rurales, desde el zoom 12 |
| `comunas.geojson` | Límites, indicadores y grupos de las comunas |
| `capas.json` | Cortes de color, promedios regionales, errores y vista inicial |
| `codigos.json` | Ubicación de cada código INE, para el buscador |

`sitio/datos/regiones.json` lista las regiones disponibles para el selector.

## Agregar una región

1. Suma su cartografía a `fuentes.toml`.
2. Suma sus totales oficiales y su vista inicial a `controles.toml`.
3. Corre los pasos 2 a 4 con `--region`.
