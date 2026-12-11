# Análisis inferencial en R

## Método
- Datos: exportaciones con origen Bogotá, enero a agosto de 2026, con kg y FOB mayores que cero (29.876 registros).
- Respuesta: log natural del valor FOB por kilogramo.
- Factores: nivel tecnológico, sector (división CIIU, 2 dígitos; los de menos de 100 registros se agrupan en "Otros sectores"), región de destino y mes.
- Pruebas por nivel tecnológico: Kruskal-Wallis, ANOVA de Welch y Levene.
- Regresión lineal con errores estándar robustos HC3. Referencias: baja tecnología, sector 20 (químicos), América del Norte y enero.
- Semilla 2026. Resultados en MySQL: `r_coeficientes`, `r_resumen_modelo`, `r_anova`, `r_pruebas`, `r_descriptivo_nivel`, `r_ajuste`. Gráficos en `R/figuras/`.

## Resultados

Mediana del valor por kilo según nivel tecnológico:

| Nivel tecnológico | n | Mediana (USD/kg) |
|---|---|---|
| Manufacturas de alta tecnología | 3.224 | 60,4 |
| Sin información | 930 | 37,2 |
| Manufacturas de baja tecnología | 10.425 | 18,3 |
| Manufacturas de tecnología media | 6.611 | 13,7 |
| Otras transacciones | 1.122 | 9,0 |
| Manufacturas basadas en recursos naturales | 4.607 | 7,9 |
| Bienes primarios | 2.957 | 7,2 |

Pruebas por nivel tecnológico: Kruskal-Wallis 3.821 (p < 2,2e-16), Welch F = 576,7 (p < 2,2e-16), Levene F = 107,8 (p = 5,3e-135).

Modelo: R² = 0,209 (ajustado 0,208), n = 29.876. Pruebas F robustas por variable:

| Variable | gl | F | Valor p |
|---|---|---|---|
| Sector | 27 | 187,0 | < 1e-100 |
| Región | 6 | 38,4 | 1,1e-46 |
| Nivel tecnológico | 6 | 33,3 | 3,2e-40 |
| Mes | 7 | 3,5 | 8,1e-4 |

Efectos principales (cambio porcentual en el valor por kilo frente a la categoría de referencia, con las demás variables constantes):

| Factor | Efecto | IC 95 % del coeficiente |
|---|---|---|
| Alta tecnología (vs. baja) | +84 % | [0,476; 0,746] |
| Bienes primarios | +75 % | [0,404; 0,716] |
| Basadas en recursos naturales | +42 % | [0,246; 0,456] |
| Tecnología media | +3 % (no significativo, p = 0,47) | [-0,052; 0,113] |
| Europa (vs. Norteamérica) | +58 % | [0,384; 0,528] |
| Oceanía | +55 % | [0,183; 0,692] |
| Asia | -30 % | [-0,490; -0,229] |
| Zona franca | -19 % | [-0,388; -0,029] |
| Sector 26 (informática y electrónica) vs. químicos | +606 % | |
| Sector 14 (confección) | +502 % | |
| Sector 19 (refinación de petróleo) | -89 % | |
| Mayo / julio (vs. enero) | -10 % / -9 % | |

Supuestos: Breusch-Pagan p < 1e-100 (heterocedasticidad), Shapiro-Wilk W = 0,950 (p < 1e-37, residuos no normales), multicolinealidad baja (GVIF^(1/(2gl)) máximo 1,62).

## Interpretación
Las diferencias en el valor por kilo se explican sobre todo por **qué se exporta**: el sector es, con diferencia, la variable más fuerte (F = 187), seguido de la región de destino y del nivel tecnológico, con fuerza parecida. El mes aporta poco: solo mayo y julio se separan de enero y por menos del 10 %. Esto coincide con el modelo de Python, donde capítulo arancelario y sector son las variables más importantes y el mes la menos.

Sin controlar nada, las manufacturas de alta tecnología son las de mayor valor por kilo (mediana de 60 USD/kg, más de ocho veces la de bienes primarios). Pero al comparar dentro de un mismo sector, la ventaja de la alta tecnología baja a +84 % y los bienes primarios pasan a estar por encima de la baja tecnología (+75 %), al contrario de lo que muestra la mediana. Eso significa que buena parte de la diferencia entre niveles tecnológicos viene del sector del producto, y no del nivel en sí.

Por destino, Europa y Oceanía pagan más por kilo que Norteamérica y Asia menos; Suramérica no se diferencia. Es una asociación: puede reflejar qué productos se envían a cada destino y no precios más altos para el mismo producto.

El modelo explica cerca del 21 % de la variación. El resto depende de factores que no están en los datos (calidad, marca, contratos) y del producto concreto, que el Random Forest captura mejor con capítulo arancelario y país.

## Limitaciones
- Asociación y no causalidad.
- Los residuos tienen colas pesadas y varianza no constante: por eso los errores estándar son robustos, pero los valores extremos (125 registros con FOB menor que 1 USD) siguen influyendo.
- Nivel tecnológico y sector están relacionados; sus efectos se leen en conjunto.
- "Otras transacciones" (+372 %) y "Sin información" agrupan operaciones heterogéneas; no se deben interpretar como un nivel tecnológico.
- Solo hay ocho meses de datos, así que no se puede evaluar estacionalidad.
