USE exportaciones;

-- 1. Dolares FOB, kilos y valor por kilo de Bogota segun nivel tecnologico (JOIN de tres tablas)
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

-- 2. Diez principales paises de destino de Bogota por dolares FOB (JOIN de tres tablas)
SELECT p.nombre AS pais, p.region, ROUND(SUM(e.dolares_fob)) AS dolares_fob
FROM exportacion e
JOIN departamento d ON d.id_departamento = e.id_departamento
JOIN pais p         ON p.id_pais = e.id_pais
WHERE d.nombre = 'Bogotá'
GROUP BY p.nombre, p.region
ORDER BY dolares_fob DESC
LIMIT 10;

-- 3. Capitulos arancelarios de Bogota con al menos 100 registros y mas de 1.000.000 USD (GROUP BY con HAVING)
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

-- 4. Sectores CIIU de Bogota cuyo valor por kilo supera el promedio nacional (subconsulta)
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

-- 5. Participacion mensual de Bogota en el total nacional (usa la vista)
SELECT anio, mes,
       ROUND(SUM(CASE WHEN departamento = 'Bogotá' THEN dolares_fob END)) AS bogota_usd,
       ROUND(SUM(dolares_fob)) AS nacional_usd,
       ROUND(100 * SUM(CASE WHEN departamento = 'Bogotá' THEN dolares_fob END) / SUM(dolares_fob), 1) AS pct_bogota
FROM v_exportacion_detalle
GROUP BY anio, mes
ORDER BY anio, mes;

-- 6. Valor por kilo de Bogota por region de destino y tipo de exportacion (usa la vista)
SELECT region, tipo_exportacion, COUNT(*) AS registros,
       ROUND(SUM(dolares_fob) / SUM(kg_netos), 2) AS usd_por_kg
FROM v_exportacion_detalle
WHERE departamento = 'Bogotá' AND kg_netos > 0
GROUP BY region, tipo_exportacion
ORDER BY region, tipo_exportacion;
