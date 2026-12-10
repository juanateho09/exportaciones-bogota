# Modelos predictivos en Python

## Método
- Datos: exportaciones con origen Bogotá, enero a agosto de 2026, con kg y FOB mayores que cero (29.876 registros).
- Respuesta: log natural del valor FOB por kilogramo.
- Predictores: nivel tecnológico, sector (división CIIU, 2 dígitos), capítulo arancelario, país, región, mes y, solo en un escenario, log de los kilos.
- Partición 80/20 y validación cruzada de 5 particiones en entrenamiento (semilla 2026). Hiperparámetros y modelo elegidos por RMSE de validación cruzada.
- Comparación: media (línea base), regresión Ridge y Random Forest, cada uno en un Pipeline.

## Resultados

| Escenario | Modelo | RMSE CV (desv.) | RMSE prueba | MAE prueba |
|---|---|---|---|---|
| (ambos) | Media | 1,895 (0,021) | 1,878 | 1,397 |
| Sin tamaño del envío | Ridge | 1,526 (0,023) | 1,513 | 1,067 |
| Sin tamaño del envío | **Random Forest** | 1,475 (0,027) | 1,433 | 0,989 |
| Con tamaño del envío | Ridge | 1,367 (0,017) | 1,354 | 0,962 |
| Con tamaño del envío | **Random Forest** | 1,283 (0,016) | 1,255 | 0,850 |

Importancia por permutación (aumento del RMSE al desordenar la variable), Random Forest:

| Variable | Sin tamaño | Con tamaño |
|---|---|---|
| log kg | — | 0,623 |
| Capítulo arancelario | 0,334 | 0,249 |
| Sector CIIU | 0,210 | 0,148 |
| País | 0,175 | 0,113 |
| Nivel tecnológico | 0,156 | 0,103 |
| Región | 0,121 | 0,093 |
| Mes | 0,027 | 0,015 |

## Interpretación
Sin usar el tamaño del envío, el Random Forest reduce el RMSE de prueba cerca de 24 % frente a la media (R² aproximado de 0,42). El error absoluto medio de 0,99 en escala logarítmica equivale a equivocarse típicamente por un factor cercano a 2,7 en el valor por kilo: el modelo ordena y compara mejor de lo que acierta valores individuales.

El producto (capítulo y sector) aporta más a la predicción que el destino; el mes aporta muy poco.

## Limitaciones
- Asociación y aporte predictivo, no causalidad.
- Capítulo, sector y nivel tecnológico están relacionados, igual que país y región: la importancia se reparte entre ellos.
- Los kilos están en el denominador de la respuesta, por lo que el escenario con tamaño del envío puede mostrar una relación en parte mecánica.
- Hay valores extremos (125 registros con FOB menor que 1 USD) que se conservaron.
- Solo hay ocho meses de datos y la partición es aleatoria: no evalúa la predicción de meses futuros.
