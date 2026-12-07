# Diccionario de datos: base `exportaciones`

Fuente: BD Exportaciones 2026 (DIAN, publicada por la Secretaría Distrital de Desarrollo Económico). Enero a agosto de 2026, todos los departamentos de origen. Licencia CC BY-NC-SA 4.0.

| Tabla | Campo | Tipo | Descripción |
|---|---|---|---|
| exportacion | id_exportacion | INT PK | Identificador del registro |
| exportacion | id_tiempo, id_departamento, id_pais, id_tipo, id_partida, id_ciiu, id_nivel, id_unidad | FK | Llaves a las dimensiones |
| exportacion | dolares_fob | DOUBLE | Valor FOB en dólares (precio de venta con la mercancía a bordo del transporte) |
| exportacion | kg_netos | DOUBLE | Peso neto en kilogramos, sin empaques innecesarios para la venta |
| exportacion | cantidad | DOUBLE | Cantidad en la unidad comercial de la partida |
| departamento | id_departamento | SMALLINT PK | Código DIVIPOLA del departamento de origen |
| departamento | nombre | VARCHAR | Nombre del departamento |
| pais | id_pais | SMALLINT PK | Código ALADI del país de destino (el que asigna la DIAN) |
| pais | nombre | VARCHAR | País de destino |
| pais | codigo_m49, iso3 | SMALLINT, CHAR(3) | Códigos de la ONU, de la hoja Correlativa ALADI vs M-49 |
| pais | region | VARCHAR | Continente derivado del ISO3; las zonas francas van como «Zona franca» |
| capitulo | id_capitulo, nombre | CHAR(2), VARCHAR | Capítulo arancelario |
| partida | id_partida, nombre, id_capitulo | CHAR(4), VARCHAR, FK | Partida arancelaria del Sistema Armonizado |
| ciiu | id_ciiu, descripcion | CHAR(4), VARCHAR | Actividad económica CIIU Rev. 4 A.C. |
| nivel_tecnologico | id_nivel, nombre | TINYINT, VARCHAR | Nivel tecnológico del bien (7 categorías) |
| tipo_exportacion | id_tipo, nombre | TINYINT, VARCHAR | Tradicional o no tradicional |
| unidad | id_unidad, nombre | VARCHAR(5), VARCHAR | Unidad comercial |
| tiempo | id_tiempo, anio, mes, trimestre | INT PK, SMALLINT, TINYINT, TINYINT | `id_tiempo` = año × 100 + mes (202601) |
| control_fuentes | todos | | Registros leídos, cargados y excluidos por archivo, y fecha de carga |
| v_exportacion_detalle | | VISTA | Hechos unidos con todas las dimensiones y `usd_por_kg` (solo con kg > 0). La lee Power BI |

## Decisiones de diseño y calidad (verificadas con los datos)
- La hoja trae 19 filas de título y notas antes del encabezado; el script las omite.
- `nivel_tecnologico` y `ciiu` van en la tabla de hechos y no dentro de `partida`: en 118 de 1.044 partidas hay más de una CIIU y en 695 más de un nivel tecnológico, así que no dependen solo de la partida.
- Sí dependen funcionalmente: partida → capítulo, y cada código → su nombre (país, partida, CIIU, capítulo, unidad). Por eso esas tablas están separadas.
- Sin nulos, sin duplicados exactos y sin duplicados por clave natural; todos los países cruzan con la correlativa.
- 8 registros nacionales con kg = 0 (ninguno de Bogotá): el valor por kilo queda indefinido y la vista lo deja en NULL.
- Hay valores muy pequeños (hasta 1e-11 USD) y muy grandes: por eso la respuesta se modela en logaritmo.
- Las medidas son DOUBLE y no DECIMAL, porque un DECIMAL redondearía a 0 los valores minúsculos.
