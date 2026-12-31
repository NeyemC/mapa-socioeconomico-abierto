# Mapa socioeconómico abierto

Índice de nivel socioeconómico y grupos GSE AIM estimados para cada manzana de Chile, en las 16 regiones, con datos públicos, código abierto y su margen de error.

Desarrollado por Neyem Cares ([NeyemC](https://github.com/NeyemC)), con apoyo de inteligencia artificial (Claude) para programar, probar los modelos y documentar.

**Región de Aysén:** colaboración de [Pablo Caro Mansilla](https://www.linkedin.com/in/pablo-caro-mansilla-989490120/), que replicó la metodología de forma independiente. Sus resultados coinciden con los del proyecto, con diferencias de hasta 0,1 puntos en el índice.

### [Abrir el mapa](https://neyemc.github.io/mapa-socioeconomico-abierto/)

![Mapa del Gran Santiago con el índice NSE estimado por zona censal](docs/mapa.png)

> **Son estimaciones, no mediciones.** El Censo no pregunta ingresos. El mapa indica cómo se repartirían los hogares de una manzana entre los grupos, no a qué grupo pertenece cada hogar. No debe usarse para asignar beneficios ni excluir a nadie.

## Qué muestra

- **Un índice NSE de 0 a 100** que resume los siete grupos de cada lugar, con su margen de error. Es una definición de este proyecto, no de AIM.
- **Otras tres capas estimadas:** hogares ABC1, hogares D y E, y grupo más probable.
- **Seis indicadores del Censo 2024, sin modelo:** escolaridad, educación terciaria, directivos y profesionales, internet fija, hacinamiento y arriendo.
- **Una ficha por lugar,** con los siete grupos (E, D, C3, C2, C1b, C1a y AB), el margen de error y la comparación con la comuna y la región.
- **Búsqueda por código INE** de manzana, entidad rural, zona o aldea, y una tabla por comuna.
- **Las 16 regiones,** con los mismos colores para que se puedan comparar, y Rapa Nui y Juan Fernández como vistas propias.

El mapa abre con todo Chile por comuna, en tres franjas. Al tocar una comuna se llega a sus manzanas. Dentro de cada región, de lejos se ven zonas censales y, al acercarse, manzanas.

## Cómo funciona

Casen tiene ingresos, pero encuesta pocos hogares. El Censo cubre casi todos los hogares, pero no pregunta ingresos. El proyecto combina ambos:

1. **Clasificar.** Cada hogar de Casen 2024 recibe su grupo con la matriz GSE AIM 2023, que cruza educación, ocupación e ingreso.
2. **Aprender.** Una regresión logística multinomial aprende cómo se relaciona cada grupo con 17 variables que también están en el Censo.
3. **Aplicar.** El modelo estima los siete grupos en 189.047 manzanas y entidades rurales, donde vive el 97,8 % de los hogares del país.
4. **Ajustar y validar.** El total regional se ajusta a Casen. Las comunas no se ajustan: sirven para comprobar el resultado.

### Qué tan bien estima

En las 27 comunas de la Región Metropolitana con 200 hogares encuestados o más, y sin usar los datos de la comuna que se predice:

| | ABC1 | D y E |
|---|---:|---:|
| Error medio | 3,5 puntos | 3,3 puntos |
| Correlación con Casen | 0,98 | 0,94 |

En todo el país hay 91 comunas con esa muestra, y el error medio es de 2,3 puntos en ABC1 y 2,6 en D y E. El detalle por región está en [el método](docs/gse.md#todas-las-regiones).

En Tarapacá solo Iquique y Alto Hospicio tienen muestra suficiente, así que la prueba fue otra: el modelo no vio ningún hogar de la región ni se ajustó a su total.

| Tarapacá | Modelo | Casen |
|---|---:|---:|
| ABC1 | 18,8 % | 20,0 % |
| D y E | 31,5 % | 30,5 % |

El margen típico en ABC1 en la Región Metropolitana va de ± 7 puntos en manzanas de 100 hogares o más a ± 20 en las de menos de 10. Ninguna fuente pública permite comprobar una manzana en particular.

El método completo, las alternativas probadas y los límites están en [`docs/gse.md`](docs/gse.md).

## Usarlo en tu computador

### Solo ver el mapa

Los datos del mapa vienen incluidos. Necesitas Python 3:

```bash
git clone https://github.com/NeyemC/mapa-socioeconomico-abierto.git
cd mapa-socioeconomico-abierto
python3 -m http.server 8000 -d sitio
```

Abre <http://localhost:8000>. No funciona abriendo `index.html` con doble clic.

### Reproducir todo desde las fuentes

Necesitas Python 3.11 o superior, unos 918 MB de descarga y un equipo con más de 8 GB de memoria: los pasos 3 y 5 ocupan unos 6 GB al leer Casen.

```bash
python3 -m venv .venv
source .venv/bin/activate      # en Windows: .venv\Scripts\activate
pip install -r requirements.txt

python3 scripts/descargar_datos.py   # 1. baja las bases oficiales
python3 scripts/limpiar_censo.py     # 2. ordena el Censo y lo cuadra con el INE
python3 scripts/estimar_gse.py       # 3. estima los grupos socioeconómicos
python3 scripts/revisar_gse.py       #    opcional: lista estimaciones que conviene mirar
python3 scripts/generar_mapa.py      # 4. actualiza los datos del sitio
python3 scripts/generar_chile.py     # 5. actualiza la portada, cuando estén todas las regiones
```

Los pasos 2 a 4 trabajan con la Región Metropolitana. Para otra región, repítelos con su número, por ejemplo `--region 1` para Tarapacá.

En Windows, usa `python` en vez de `python3`. En Ubuntu, si falla el primer comando, instala `python3-venv`.

El paso 2 se detiene si los totales no coinciden con los que publica el INE. `descargar_datos.py --help` muestra cómo bajar solo una parte.

## Qué hay en cada carpeta

| Ruta | Contenido |
|---|---|
| `scripts/` | Los cinco pasos, en orden, la revisión de estimaciones raras y la validación dentro de las comunas |
| `modelo/` | Matriz GSE AIM 2023 y resultados de la validación |
| `sitio/` | La página: HTML, JavaScript y datos ya procesados. No usa servidor ni base de datos |
| `docs/` | [Datos y variables](docs/datos.md), [método y límites](docs/gse.md) y [licencias](docs/licencias.md) |
| `tests/` | Pruebas automáticas, con datos inventados |
| `fuentes.toml` | Enlaces oficiales de descarga |
| `CAMBIOS.md` | Versiones y qué trajo cada una |
| `controles.toml` | Regiones disponibles y totales oficiales para la cuadratura |

Las bases originales quedan en `data/`, que no se sube al repositorio.

## Límites principales

- **Los extremos se suavizan.** En las comunas con menos ABC1, el modelo tiende a estimar unos puntos de más.
- **Los recintos colectivos quedan fuera.** Donde más de un 20 % de las personas no vive en hogares (cárceles, residencias, cuarteles), no se estima.
- **Las diferencias pequeñas son empates.** Muchas manzanas tienen menos de 30 hogares, así que conviene mirar el margen.
- **El grupo más probable simplifica demasiado.** Cerca de la mitad de las manzanas queda en C3 y un 37 % en D, aunque casi siempre hay varios grupos mezclados.
- **Las comunas chicas casi no se pueden comprobar.** En Camiña, Casen encuestó 25 hogares, y en diez comunas no hay encuesta, así que no se estiman.
- **Casen no está diseñada para representar comunas.** El Ministerio no recomienda estimaciones a ese nivel; aquí se usan solo como contraste.

## Lo que viene

- Lograr que alguien externo reproduzca los resultados de más regiones, como ya se hizo con Aysén.
- Reconocer mejor al grupo AB en las comunas de más ingresos.

¿Encontraste un barrio que no calza o un error? [Abre un issue](https://github.com/NeyemC/mapa-socioeconomico-abierto/issues) con el código INE de la manzana.

## Fuentes y licencias

> INE, Censo de Población y Vivienda 2024. Ministerio de Desarrollo Social y Familia, encuesta Casen 2024. AIM Chile, matriz GSE AIM 2023. Procesamiento propio. Ninguna de estas instituciones respalda este proyecto.

- **Código:** [MIT](LICENSE).
- **Datos de `sitio/datos/`:** [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es), como exige la licencia del INE.
- **Todo lo demás:** el detalle está en [`docs/licencias.md`](docs/licencias.md).

**Antecedente:** el [Mapa Socioeconómico de Chile 2026](https://www.feedbackresearch.cl/mapa-socioeconmico-de-chile-2026), de Feedback Research. Este proyecto es independiente y no usa su código, sus textos ni sus datos.

## Pruebas

```bash
pip install pytest -r requirements.txt
pytest
```
