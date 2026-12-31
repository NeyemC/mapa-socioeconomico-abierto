# Datos

Los scripts trabajan con una región a la vez (`--region`, 13 si no se indica). Los archivos llevan su número: `r13_` para la Región Metropolitana, `r01_` para Tarapacá, y así con las 16.

## Datos limpios del Censo

`scripts/limpiar_censo.py` genera `rNN_unidades.parquet` y `rNN_zonas.parquet` (GeoParquet, EPSG:4326), `rNN_comunas.csv` y `rNN_control.json`.

### Cuadratura con el INE

En las 16 regiones, lo que está en el mapa más lo que no tiene manzana asignada suma exactamente el total del INE:

| Región | Personas | sin manzana | Hogares | sin manzana | Viviendas | Viviendas ocupadas |
|---|---:|---:|---:|---:|---:|---:|
| Arica y Parinacota | 244.569 | 7.139 | 80.620 | 2.396 | 88.362 | 79.276 |
| Tarapacá | 369.806 | 10.896 | 121.511 | 3.794 | 143.175 | 122.072 |
| Antofagasta | 635.416 | 17.027 | 213.747 | 6.571 | 231.618 | 212.563 |
| Atacama | 299.180 | 4.283 | 103.057 | 1.683 | 139.427 | 106.038 |
| Coquimbo | 832.864 | 15.628 | 292.567 | 6.469 | 372.592 | 298.891 |
| Valparaíso | 1.896.053 | 29.143 | 701.072 | 11.026 | 913.524 | 729.193 |
| Metropolitana | 7.400.741 | 108.997 | 2.599.621 | 42.138 | 2.763.387 | 2.619.563 |
| O'Higgins | 987.228 | 5.491 | 350.372 | 1.992 | 407.809 | 357.577 |
| Maule | 1.123.008 | 8.522 | 406.964 | 3.365 | 486.421 | 417.343 |
| Ñuble | 512.289 | 4.083 | 190.402 | 1.726 | 234.706 | 196.212 |
| Biobío | 1.613.059 | 6.999 | 579.170 | 2.545 | 660.465 | 585.187 |
| La Araucanía | 1.010.423 | 6.877 | 373.360 | 2.789 | 480.958 | 392.995 |
| Los Ríos | 398.230 | 4.710 | 148.643 | 1.908 | 183.358 | 155.172 |
| Los Lagos | 890.284 | 19.459 | 332.395 | 8.328 | 403.894 | 348.641 |
| Aysén | 100.745 | 2.394 | 39.964 | 880 | 52.208 | 42.610 |
| Magallanes | 166.537 | 2.576 | 63.062 | 991 | 76.492 | 67.130 |
| **Chile** | **18.480.432** | **254.224** | **6.596.527** | **98.601** | **7.638.396** | **6.730.463** |

- **Antártica.** El Censo contó 60 personas en la comuna, todas fuera de hogares. La cartografía del INE no la incluye, así que no se dibuja ni se suma.
- **Islas del sur.** En Los Lagos, Aysén y Magallanes, los límites comunales se dibujan con menos detalle y sin los islotes más chicos, porque los canales tienen miles de islas. Las manzanas y entidades no cambian.
- **La Araucanía.** 23.595 viviendas ocupadas (6 %) no tuvieron entrevista, por moradores ausentes u otras razones. Sus hogares no están en los datos.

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

`sitio/datos/regiones.json` lista las opciones del selector: las regiones, Rapa Nui y Juan Fernández.

`scripts/generar_chile.py` escribe la portada en `sitio/datos/chile/`: `comunas.geojson`, `regiones.geojson` y `capas.json`. Chile aparece en tres franjas, cada una a su propia escala. Sus coordenadas son solo para ese dibujo: no sirven para medir ni ubicar lugares.

## Cómo se agregó cada región

1. Suma su cartografía a `fuentes.toml`.
2. Suma sus totales oficiales y su vista inicial a `controles.toml`.
3. Corre los pasos 2 a 4 con `--region`.
4. Actualiza la portada con `scripts/generar_chile.py`.
