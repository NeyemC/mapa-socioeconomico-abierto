# Modelo

- **`matriz_gse_aim_2023.csv`:** grupo socioeconómico según educación (1 a 5), ocupación (1 a 6) y tramo de ingreso (1 a 7) del principal sostenedor del hogar. Es la clasificación de AIM Chile, publicada en *Actualización y Manual de Aplicación GSE AIM 2023* (enero de 2024).
- **`validacion_r13.json` y `validacion_r01.json`:** resultados de `scripts/estimar_gse.py` para la Región Metropolitana y Tarapacá. Hay uno por región, con su número.
- **`validacion_subcomunal_r13.json` y `validacion_subcomunal_r01.json`:** resultados de `scripts/validar_subcomunal.py`, que prueba el modelo dentro de cada comuna.

## Códigos

| Código | Educación | Ocupación |
|---|---|---|
| 1 | Sin estudios o básica incompleta | Trabajadores no calificados |
| 2 | Básica completa | Oficiales, operarios y artesanos |
| 3 | Media, completa o no | Servicios y ventas, agricultores calificados, operadores, sin información |
| 4 | Técnica, completa o no, o universitaria incompleta | Empleados de oficina |
| 5 | Universitaria completa o postgrado | Técnicos y profesionales de nivel medio |
| 6 | | Directivos y profesionales de nivel alto |

## Procedencia de la matriz

Los valores se tomaron de la función `rec_nse_aim2023` de [desuctools](https://github.com/desuc/desuctools) y se contrastaron con el manual: coinciden las 210 celdas. desuctools se distribuye con esta licencia:

> MIT License. Copyright (c) 2020 Dirección de Estudios Sociales
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
