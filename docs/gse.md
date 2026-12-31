# Cómo se estiman los grupos socioeconómicos

`scripts/estimar_gse.py` estima qué porcentaje de los hogares de cada manzana pertenece a cada grupo de la clasificación GSE AIM 2023: E, D, C3, C2, C1b, C1a y AB.

## Clasificación en Casen 2024

- **Matriz:** educación × ocupación del principal sostenedor × tramo de ingreso (`modelo/matriz_gse_aim_2023.csv`).
- **Ingreso:** ingreso monetario del hogar dividido por el número de personas elevado a 0,7. El manual titula las tablas como ingreso autónomo, pero su fórmula usa el ingreso total. Con Casen 2022, el monetario queda a 3 puntos de la distribución que publica AIM y el autónomo, a 9.
- **Tramos:** los del manual, llevados de noviembre de 2022 a noviembre de 2024 con el IPC (4,8 % y 4,2 %).
- **Ocupación de quienes no trabajan:** Casen no pregunta la última ocupación, así que van a «sin información».

En la validación con Casen 2022, el grupo E da 8 % y AIM publica 6 %. La base de Casen 2022 se actualizó después de ese cálculo, lo que podría explicar parte de la diferencia.

## Modelo

Regresión logística multinomial, entrenada con los conglomerados de Casen de todo el país. Usa 17 variables medidas igual en Casen y en el Censo: escolaridad, % con secundaria y con terciaria, nueve grupos de ocupación, % que trabaja, % de menores de 14 y de 60 o más, personas por hogar y % de hogares unipersonales.

Se aplica a cada manzana y entidad rural con hogares. El total regional se ajusta a Casen, que es representativa a ese nivel; las comunas no se ajustan. Las zonas y comunas son la suma de sus manzanas.

### Alternativas probadas

Error medio en conglomerados de la RM no vistos, promedio de ABC1 y de D y E:

| Alternativa | Error (puntos) |
|---|---:|
| Solo escolaridad | 13,6 |
| **Logística con 17 variables** | **10,9** |
| Además internet, arriendo, departamentos y hacinamiento | 10,8 |
| Además ocho grupos de variables (rama, transporte, estado civil y otras) | 10,7 |
| Logística con combinaciones de variables | 10,8 |
| Gradient boosting | 11,2 |
| Random forest | 11,7 |

## Índice NSE

Resume en un número los siete grupos de un lugar. Cada hogar aporta un puntaje según su grupo, y el índice es el promedio:

| E | D | C3 | C2 | C1b | C1a | AB |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 16,7 | 33,3 | 50 | 66,7 | 83,3 | 100 |

Va de 0, si todos los hogares fueran E, a 100, si todos fueran AB. En Casen 2024, el promedio de Chile es 39,9.

- **Es una definición de este proyecto, no de AIM.** Usa sus grupos, pero no su respaldo.
- **Supone distancias iguales entre grupos.** Se probaron otros dos puntajes, uno según el ingreso medio de cada grupo y otro según su peso en el país. Los tres ordenan las manzanas casi igual (correlación de rangos de 1,00).
- **No agrega información nueva.** Se calcula desde los mismos siete grupos y ordena los lugares casi como el ABC1 (0,99). Su ventaja es usar toda la distribución, distinguir mejor en la mitad de la escala y permitir comparar.
- **Un promedio no muestra la mezcla.** Dos lugares con el mismo puntaje pueden tener repartos distintos. Por eso la ficha incluye los siete grupos.

Al predecir comunas no vistas, la correlación con Casen por conglomerado es de 0,91. La del ABC1 es de 0,87 y la de D y E, de 0,80.

La tabla con las 16 regiones está en [Todas las regiones](#todas-las-regiones).

El margen típico, al 90 %, va de ± 5 puntos en lugares de 100 hogares o más a ± 12 o 13 en los de menos de 10. Con conglomerados no vistos, el valor observado cae dentro del margen el 96 % de las veces.

**En la parte más alta, el índice no ordena bien las comunas.** Da 77,5 a Providencia y 77,1 a Vitacura, pero en Casen son 73,8 y 83,3. El modelo reconoce mal al grupo AB, porque lo separa sobre todo el ingreso, que el Censo no pregunta.

## Validación

Los resultados de cada corrida están en [`modelo/`](../modelo/). En la Región Metropolitana, cada comuna se predijo sin usar su propia muestra. En las 27 comunas con 200 hogares encuestados o más:

| | ABC1 | D y E |
|---|---:|---:|
| Error medio (puntos) | 3,5 | 3,3 |
| Correlación | 0,98 | 0,94 |

Cerca de 2 puntos de ese error se deben a que Casen encuesta pocos hogares por comuna. El Ministerio no recomienda estimaciones comunales con Casen: aquí se usan solo como contraste.

### Dentro de las comunas

Una comuna puede calzar aunque sus sectores estén mal estimados, si los errores se compensan al sumar. Para comprobarlo, `scripts/validar_subcomunal.py` predice cada conglomerado de Casen (unos 5 hogares) con un modelo que no vio ningún hogar de su comuna. Luego ordena los conglomerados de cada comuna según el ABC1 estimado y compara cada cuarto con lo observado. Son las 42 comunas de la Región Metropolitana con 20 conglomerados o más.

| ABC1 | Modelo | Casen |
|---|---:|---:|
| Cuarto más bajo | 9,2 % | 9,1 % |
| Segundo | 20,8 % | 20,5 % |
| Tercero | 31,6 % | 33,4 % |
| Cuarto más alto | 53,7 % | 54,0 % |

En promedio, los errores no se compensan. En comunas concretas puede haber diferencias. Por tercios, con muestras de 31 a 223 hogares cada uno:

| ABC1, modelo / Casen | Bajo | Medio | Alto |
|---|---:|---:|---:|
| Huechuraba | 5 / 3 % | 26 / 28 % | 80 / 78 % |
| Peñalolén | 5 / 1 % | 11 / 9 % | 54 / 61 % |
| Las Condes | 44 / 56 % | 81 / 80 % | 93 / 93 % |

En Peñalolén el modelo suaviza algo los extremos, y en Las Condes se queda corto en el tercio más bajo. En Tarapacá solo se puede probar en Iquique y Alto Hospicio: el cuarto más bajo da 4,5 % contra 3,3 %, y el más alto, 47,5 % contra 52,0 %.

Esta prueba no es una validación independiente de cada manzana. Usa la misma encuesta, aunque con comunas no vistas, y los datos de Casen en vez de los del Censo. Casen tampoco publica la ubicación de los conglomerados, así que no se pueden contrastar con manzanas concretas.

### Todas las regiones

Cada región se predijo sin usar ninguno de sus hogares y sin ajustar el total. La última columna es otra prueba: el error en las comunas con 200 hogares encuestados o más, sin usar los datos de la comuna, pero con el total regional ajustado.

| Región | Índice, modelo / Casen | ABC1 | D y E | Error medio del índice por comuna |
|---|---:|---:|---:|---:|
| Arica y Parinacota | 37,6 / 36,3 | 17,9 / 16,2 | 31,7 / 32,8 | dice poco: 1 comuna |
| Tarapacá | 38,0 / 38,9 | 18,8 / 20,0 | 31,5 / 30,5 | dice poco: 2 comunas |
| Antofagasta | 39,6 / 41,6 | 21,5 / 23,4 | 30,4 / 26,1 | dice poco: 2 comunas |
| Atacama | 35,7 / 37,0 | 16,8 / 17,9 | 36,9 / 33,2 | 2,0 puntos (3 comunas) |
| Coquimbo | 35,1 / 34,5 | 16,3 / 15,9 | 38,4 / 39,3 | 1,3 puntos (3 comunas) |
| Valparaíso | 38,6 / 37,8 | 20,5 / 19,0 | 32,7 / 32,9 | 1,4 puntos (10 comunas) |
| Metropolitana | 45,1 / 46,5 | 30,1 / 31,5 | 25,0 / 23,5 | 2,3 puntos (27 comunas) |
| O'Higgins | 32,6 / 34,1 | 13,1 / 14,1 | 42,8 / 39,3 | 1,2 puntos (7 comunas) |
| Maule | 31,3 / 29,9 | 12,3 / 11,1 | 46,2 / 48,4 | 1,1 puntos (8 comunas) |
| Ñuble | 32,5 / 31,2 | 13,9 / 13,3 | 44,5 / 47,3 | 1,4 puntos (3 comunas) |
| Biobío | 36,9 / 36,2 | 19,7 / 18,0 | 37,6 / 38,1 | 1,3 puntos (9 comunas) |
| La Araucanía | 33,0 / 30,9 | 14,6 / 13,6 | 43,9 / 48,7 | 2,2 puntos (5 comunas) |
| Los Ríos | 35,4 / 34,6 | 17,2 / 17,2 | 39,1 / 42,0 | 1,4 puntos (4 comunas) |
| Los Lagos | 34,9 / 35,6 | 16,5 / 16,9 | 40,0 / 38,0 | 0,9 puntos (3 comunas) |
| Aysén | 38,4 / 41,8 | 20,4 / 25,5 | 33,2 / 29,8 | dice poco: 2 comunas |
| Magallanes | 41,2 / 43,9 | 22,7 / 26,0 | 26,8 / 22,6 | dice poco: 2 comunas |

- **Donde el modelo falla más sin ver la región.** En el ABC1 se queda corto en Aysén (5,1 puntos) y Magallanes (3,3). En D y E se queda corto en La Araucanía (4,8) y se pasa en Antofagasta (4,3) y Magallanes (4,2). El ajuste al total regional lo corrige en conjunto, no en cada lugar.
- **Donde casi no se puede comprobar.** En Arica y Parinacota solo Arica tiene muestra suficiente. Como el total regional se ajusta a Casen, esa comuna calza por construcción.
- **Magallanes.** En sus dos comunas comparables, el error en D y E es de 4,4 puntos, el mayor del país.
- **Comunas sin Casen.** Son diez: Ollagüe, Isla de Pascua, Juan Fernández, Cochamó, Chaitén, Futaleufú, Hualaihué, Palena, Guaitecas y O'Higgins. Muestran sus datos del Censo, pero no el GSE.

### Tarapacá

Solo Iquique y Alto Hospicio tienen 200 hogares encuestados o más, y juntas son el 92 % de los hogares. Como el total regional se ajusta a Casen, es casi seguro que esas dos comunas calcen, y la prueba comunal dice poco. Por eso se hizo otra más exigente: predecir la región sin usar ninguno de sus hogares ni ajustar el total.

| | Modelo | Casen |
|---|---:|---:|
| ABC1 | 18,8 % | 20,0 % |
| D y E | 31,5 % | 30,5 % |

En la Región Metropolitana, la misma prueba da 30,1 % de ABC1 contra 31,5 %, y 25,0 % de D y E contra 23,5 %. En las otras cinco comunas de Tarapacá, Casen encuestó entre 25 y 96 hogares, así que su estimación casi no se puede comprobar.

### La Araucanía

Es la primera región con mucha población rural: un tercio de sus hogares. El modelo que no vio la región se queda corto en los grupos bajos: 43,9 % de D y E contra 48,7 % en Casen. El ajuste al total regional lo corrige sin decirle qué es rural, y el campo y la ciudad quedan cerca de Casen:

| | Mapa | Casen |
|---|---:|---:|
| ABC1, urbano | 17,5 % | 15,8 % |
| ABC1, rural | 5,5 % | 7,7 % |
| D y E, urbano | 40,8 % | 42,8 % |
| D y E, rural | 65,3 % | 64,7 % |

En las cinco comunas con 200 hogares encuestados o más, el error medio es de 2,7 puntos en ABC1 y 3,8 en D y E. Ninguna es mayormente rural. En esas, Casen encuestó 136 hogares o menos, así que su estimación se comprueba en conjunto y no una por una.

### Valparaíso y Biobío

| | Valparaíso, mapa / Casen | Biobío, mapa / Casen |
|---|---:|---:|
| ABC1, sin ver la región | 20,5 / 19,0 % | 19,7 / 18,0 % |
| D y E, sin ver la región | 32,7 / 32,9 % | 37,6 / 38,1 % |
| Error medio en ABC1 por comuna | 2,7 puntos (10 comunas) | 2,0 puntos (9 comunas) |
| Error medio en D y E por comuna | 1,6 puntos | 2,4 puntos |
| ABC1, urbano | 19,9 / 19,9 % | 19,7 / 19,7 % |
| ABC1, rural | 12,5 / 8,3 % | 7,4 / 4,4 % |
| D y E, urbano | 31,7 / 31,3 % | 35,2 / 35,3 % |
| D y E, rural | 42,3 / 51,3 % | 56,5 / 61,3 % |

**En las zonas rurales de estas dos regiones el mapa da menos D y E que Casen,** sobre todo en Valparaíso, con 9 puntos menos. En La Araucanía no ocurre. La diferencia no parece venir del modelo: aplicado a los hogares rurales de Casen, da 49,3 % en Valparaíso y 59,6 % en Biobío, cerca de lo observado. Lo que cambia es el perfil de la población: en el campo de Valparaíso, el Censo registra 24,6 % de adultos con educación terciaria y Casen, 16,0 %. Con los datos disponibles no se puede saber cuál de los dos lo describe mejor. El intervalo de Casen, al 95 %, va de 42 a 59 % en Valparaíso y de 57 a 65 % en Biobío.

Casen no encuesta Isla de Pascua ni Juan Fernández. El mapa muestra sus datos del Censo, pero no estima el GSE.

### Aysén

La replicó [Pablo Caro Mansilla](https://www.linkedin.com/in/pablo-caro-mansilla-989490120/) de forma independiente. En los 1.815 lugares que estimó, sus resultados y los de este proyecto difieren en 0,1 puntos del índice como máximo.

**Es la región donde el modelo falla más si no la ha visto:** da 38,4 puntos contra 41,8 en Casen, y 20,4 % de ABC1 contra 25,5 %. El ajuste al total regional lo corrige en conjunto, pero dentro de las comunas queda corto: del cuarto más bajo al más alto, sin ese ajuste, da 26, 32, 41 y 55 puntos, y Casen, 28, 37, 44 y 57.

El índice rural (44 puntos) es mayor que el urbano (41). Casen muestra lo mismo: 46 y 41.

Casen no encuesta Guaitecas ni O'Higgins, así que no se estiman. En Tortel hay 24 hogares encuestados: se estima, pero no se puede comprobar.

## Margen de error

Suma el azar de tener pocos hogares, el parecido entre vecinos que el modelo no explica y la incertidumbre de la muestra de Casen (100 réplicas). Margen típico en ABC1 en la Región Metropolitana, al 90 %:

| Hogares en la manzana | Puntos |
|---|---:|
| 1 a 9 | ± 20 |
| 10 a 19 | ± 16 |
| 20 a 39 | ± 11 |
| 40 a 99 | ± 9 |
| 100 o más | ± 7 |

En Tarapacá va de ± 7 a ± 13. Es menor en las manzanas chicas porque hay menos ABC1, no porque la estimación sea mejor.

En grupos de Casen de 3 a 20 hogares, el valor observado cayó dentro del margen al menos el 94 % de las veces.

## Revisión antes de publicar

`scripts/revisar_gse.py` busca estimaciones raras, que las pruebas por comuna no detectan porque se diluyen: demasiadas personas por hogar, un ABC1 muy lejos de lo habitual para la escolaridad del lugar, o muy distinto al de las vecinas sin que la escolaridad lo explique. Se creó después de encontrar cárceles mostradas como 100 % ABC1. Aplicado a esa versión, marca los ocho casos con más de 95 % de ABC1 y un recinto colectivo.

En la versión actual marca 158 lugares en todo el país, con 1.092 hogares. Son casi todos manzanas chicas, donde pocas personas mueven el resultado. Una marca no significa que haya un error.

También se comprobó en Casen, con conglomerados no vistos, que el margen funciona cuando trabaja poca gente: con 2 ocupados o menos, el valor observado cae dentro el 92 % de las veces.

## Límites

- **No se puede comprobar una manzana en particular.** Lo validado es el método, con grupos de hogares de tamaño parecido y con comunas.
- **Los recintos colectivos no se estiman.** El INE cuenta en la manzana a quienes viven en cárceles, residencias o cuarteles, y a personas en situación de calle, pero Casen solo encuesta hogares. El tamaño del hogar se calcula sin esas personas y, donde son más de un 20 % (y al menos 5), la manzana queda sin estimación. Son 788 en todo el país. Las zonas y comunas suman solo el resto de sus manzanas; el caso extremo es la zona 1311401008, en Las Condes, donde queda fuera el 64 % de los hogares. Una versión anterior no hacía esta separación y mostraba algunas cárceles como 100 % ABC1.
- **El margen es aproximado.** No incluye posibles errores de la regla de clasificación.
- **Los extremos se suavizan.** En las comunas con menos ABC1, el modelo tiende a estimar unos puntos de más.
- **El grupo más probable simplifica demasiado.** Cerca de la mitad de las manzanas queda en C3 y un 37 % en D, y E y C1b casi no aparecen. Conviene leer el reparto completo.
- **No sirve para hogares.** No debe usarse para asignar beneficios ni excluir a nadie.
