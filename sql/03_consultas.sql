-- =====================================================================
-- 03_consultas.sql
-- Seis consultas de verificacion y exploracion sobre la base. Sirven para
-- comprobar que la carga quedo bien y para tener una primera lectura de
-- los datos antes del analisis en R y Python. Todas se centran en Bogota.
-- =====================================================================
USE exportaciones;

-- ---------------------------------------------------------------------
-- 1. Valor por kilo de Bogota segun nivel tecnologico (JOIN de tres tablas).
-- El valor por kilo se calcula como total de dolares / total de kilos, no como
-- promedio de promedios. Se excluyen los registros con 0 kilos.
-- ---------------------------------------------------------------------
SELECT n.nombre AS nivel_tecnologico,
       COUNT(*) AS registros,
       ROUND(SUM(e.dolares_fob)) AS dolares_fob,
       ROUND(SUM(e.kg_netos)) AS kg_netos,
       ROUND(SUM(e.dolares_fob) / SUM(e.kg_netos), 2) AS usd_por_kg
FROM exportacion e
JOIN departamento d      ON d.id_departamento = e.id_departamento
JOIN nivel_tecnologico n ON n.id_nivel = e.id_nivel
WHERE d.nombre = 'Bogotá' AND e.kg_netos > 0
GROUP BY n.nombre
ORDER BY usd_por_kg DESC;

-- ---------------------------------------------------------------------
-- 2. Los diez principales paises de destino de Bogota por dolares FOB
-- (JOIN de tres tablas). Muestra tambien la region del pais.
-- ---------------------------------------------------------------------
SELECT p.nombre AS pais, p.region, ROUND(SUM(e.dolares_fob)) AS dolares_fob
FROM exportacion e
JOIN departamento d ON d.id_departamento = e.id_departamento
JOIN pais p         ON p.id_pais = e.id_pais
WHERE d.nombre = 'Bogotá'
GROUP BY p.nombre, p.region
ORDER BY dolares_fob DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- 3. Capitulos del arancel con peso real (GROUP BY con HAVING).
-- HAVING filtra despues de agrupar: dejamos solo los capitulos con al menos
-- 100 registros y mas de 1.000.000 USD, para que no aparezcan casos pequenos
-- o ruidosos. Aqui el capitulo se obtiene pasando por la partida.
-- ---------------------------------------------------------------------
SELECT c.id_capitulo, c.nombre AS capitulo,
       COUNT(*) AS registros,
       ROUND(SUM(e.dolares_fob)) AS dolares_fob,
       ROUND(SUM(e.dolares_fob) / SUM(e.kg_netos), 2) AS usd_por_kg
FROM exportacion e
JOIN departamento d ON d.id_departamento = e.id_departamento
JOIN partida pa     ON pa.id_partida = e.id_partida
JOIN capitulo c     ON c.id_capitulo = pa.id_capitulo
WHERE d.nombre = 'Bogotá' AND e.kg_netos > 0
GROUP BY c.id_capitulo, c.nombre
HAVING COUNT(*) >= 100 AND SUM(e.dolares_fob) > 1000000
ORDER BY usd_por_kg DESC
LIMIT 15;

-- ---------------------------------------------------------------------
-- 4. Sectores CIIU de Bogota cuyo valor por kilo supera el promedio
-- nacional (subconsulta). La subconsulta de abajo calcula una sola vez el
-- valor por kilo de todo el pais, y el HAVING compara cada sector contra ese numero.
-- ---------------------------------------------------------------------
SELECT ci.id_ciiu, ci.descripcion AS sector,
       ROUND(SUM(e.dolares_fob) / SUM(e.kg_netos), 2) AS usd_por_kg
FROM exportacion e
JOIN departamento d ON d.id_departamento = e.id_departamento
JOIN ciiu ci        ON ci.id_ciiu = e.id_ciiu
WHERE d.nombre = 'Bogotá' AND e.kg_netos > 0
GROUP BY ci.id_ciiu, ci.descripcion
HAVING SUM(e.dolares_fob) / SUM(e.kg_netos) >
       (SELECT SUM(dolares_fob) / SUM(kg_netos) FROM exportacion WHERE kg_netos > 0)
ORDER BY usd_por_kg DESC
LIMIT 15;

-- ---------------------------------------------------------------------
-- 5. Que porcentaje del total nacional aporta Bogota cada mes (usa la vista).
-- El CASE suma los dolares solo cuando el departamento es Bogota; la suma
-- sin CASE es el total del pais. Es la misma idea que la medida
-- "Participacion Bogota" de Power BI.
-- ---------------------------------------------------------------------
SELECT anio, mes,
       ROUND(SUM(CASE WHEN departamento = 'Bogotá' THEN dolares_fob END)) AS bogota_usd,
       ROUND(SUM(dolares_fob)) AS nacional_usd,
       ROUND(100 * SUM(CASE WHEN departamento = 'Bogotá' THEN dolares_fob END) / SUM(dolares_fob), 1) AS pct_bogota
FROM v_exportacion_detalle
GROUP BY anio, mes
ORDER BY anio, mes;

-- ---------------------------------------------------------------------
-- 6. Valor por kilo de Bogota por region de destino y tipo de exportacion
-- (usa la vista). Cruza dos categorias para ver si el destino se comporta
-- distinto en exportaciones tradicionales y no tradicionales.
-- ---------------------------------------------------------------------
SELECT region, tipo_exportacion, COUNT(*) AS registros,
       ROUND(SUM(dolares_fob) / SUM(kg_netos), 2) AS usd_por_kg
FROM v_exportacion_detalle
WHERE departamento = 'Bogotá' AND kg_netos > 0
GROUP BY region, tipo_exportacion
ORDER BY region, tipo_exportacion;
