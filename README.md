# Proyecto final: exportaciones de Bogotá

Parte de la base de datos (Ingeniero de datos). Flujo: MySQL guarda, R y Python leen y escriben resultados, Power BI solo lee.

## Reproducir la base
1. Instalar MySQL y Python 3.10 o superior: `pip install -r requirements.txt`.
2. Descargar `bd_exportaciones2026.xlsx` (Datos Abiertos Bogotá, dataset «Exportaciones Bogotá») y ponerlo en `datos/`. Pesa ~20 MB y no se sube al repositorio.
3. Crear la base: ejecutar `sql/01_crear_base.sql` como root (en Workbench o con `mysql -u root -p < sql/01_crear_base.sql`).
4. Crear usuarios: editar la clave en `sql/02_usuarios.sql` y ejecutarlo. El usuario `estudiante` escribe y `powerbi_lector` solo lee.
5. Copiar `.env.example` a `.env` y poner `MYSQL_CLAVE=` con la clave de `estudiante`. El `.env` no se sube.
6. Cargar los datos: `python python/carga_exportaciones.py`. Debe imprimir 177714 filas leídas y cargadas.
7. Opcional: ejecutar `sql/03_consultas.sql` (consultas del proyecto).

Plan B sin servidor MySQL: definir `DB_URL=sqlite:///exportaciones.db` en el `.env` (la base se crea con el mismo esquema, quitando las líneas de base de datos y `AUTO_INCREMENT`).

## Carpetas
`datos/` fuentes y catálogo de regiones · `sql/` scripts · `python/` carga y modelos · `R/` análisis · `powerbi/` tablero · `informe/` diagrama y texto · `docs/` diccionario.
