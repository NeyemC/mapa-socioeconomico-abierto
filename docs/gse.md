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

## Validación

Los resultados de cada corrida están en [`modelo/validacion.json`](../modelo/validacion.json). Cada comuna se predijo sin usar su propia muestra. En las 27 comunas con 200 hogares encuestados o más:

| | ABC1 | D y E |
|---|---:|---:|
| Error medio (puntos) | 3,5 | 3,2 |
| Correlación | 0,98 | 0,94 |

Cerca de 2 puntos de ese error se deben a que Casen encuesta pocos hogares por comuna. El Ministerio no recomienda estimaciones comunales con Casen: aquí se usan solo como contraste.

## Margen de error

Suma el azar de tener pocos hogares, el parecido entre vecinos que el modelo no explica y la incertidumbre de la muestra de Casen (100 réplicas). Margen típico en ABC1, al 90 %:

| Hogares en la manzana | Puntos |
|---|---:|
| 1 a 9 | ± 20 |
| 10 a 19 | ± 16 |
| 20 a 39 | ± 11 |
| 40 a 99 | ± 9 |
| 100 o más | ± 7 |

En grupos de Casen de 3 a 20 hogares, el valor observado cayó dentro del margen al menos el 94 % de las veces.

## Límites

- **No se puede comprobar una manzana en particular.** Lo validado es el método, con grupos de hogares de tamaño parecido y con comunas.
- **El margen es aproximado.** No incluye posibles errores de la regla de clasificación.
- **Los extremos se suavizan.** En las comunas con menos ABC1, el modelo tiende a estimar unos puntos de más.
- **El grupo más probable simplifica demasiado.** Cerca del 60 % de las manzanas queda en C3, y E y C1b casi no aparecen. Conviene leer el reparto completo.
- **No sirve para hogares.** No debe usarse para asignar beneficios ni excluir a nadie.
