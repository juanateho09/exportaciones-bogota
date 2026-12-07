# Proyecto final: exportaciones de Bogotá

Pregunta: ¿qué factores se asocian con el valor FOB por kilogramo de las exportaciones de Bogotá y qué tan bien se puede predecir?

Flujo: MySQL guarda, R y Python leen y escriben sus resultados, Power BI solo lee. Datos: BD Exportaciones 2026 (DIAN, publicada por la Secretaría Distrital de Desarrollo Económico), enero a agosto de 2026, todos los departamentos; el análisis se centra en Bogotá (29.876 de 177.714 registros).

## 1. Reproducir la base (cada integrante, una vez, en su computador)
1. Instalar MySQL y Python 3.10 o superior: `pip install -r requirements.txt`.
2. El archivo `datos/bd_exportaciones2026.xlsx` (20 MB) ya viene en el repositorio, para que todos trabajen con los mismos datos. Fuente: Datos Abiertos Bogotá, dataset «Exportaciones Bogotá», descargado el 7 de diciembre de 2026 de https://datosabiertos.bogota.gov.co/dataset/e1913a71-5964-4da0-9721-3666316e0c20/resource/5e6d2211-1e13-4704-8a12-50e2cbab60a5/download/bd_exportaciones2026.xlsx . El portal reemplaza el archivo en esa misma dirección cuando actualiza los datos, por eso se guarda una copia aquí.
3. Crear la base: ejecutar `sql/01_crear_base.sql` como root (en Workbench o con `mysql -u root -p < sql/01_crear_base.sql`).
4. Crear usuarios: en `sql/02_usuarios.sql` cambiar `CAMBIAR_CLAVE_ESTUDIANTE` y `CAMBIAR_CLAVE_LECTOR` por claves propias y ejecutarlo como root. Crea `estudiante` (escribe, lo usan R y Python) y `powerbi_lector` (solo lee, lo usa Power BI). No se sube la versión con claves reales.
5. Copiar `.env.example` a `.env` y poner `MYSQL_CLAVE=` con la clave que le puso a `estudiante`. El `.env` no se sube.
6. Cargar los datos: `python python/carga_exportaciones.py`. Debe imprimir `leidas: 177714 | cargadas: 177714`.
7. Opcional: ejecutar `sql/03_consultas.sql` (consultas del proyecto).

Plan B sin servidor MySQL: definir `DB_URL=sqlite:///exportaciones.db` en el `.env`.

## 2. Trabajar con los datos (R, Python y Power BI)
Cada integrante tiene su propia copia de la base en su computador (paso 1). Lo que cambia entre integrantes es solo la clave.

**Qué leer.** La vista `v_exportacion_detalle` trae cada registro con todas sus dimensiones y la columna `usd_por_kg` (dólares FOB / kg; vacía cuando kg = 0). Para el análisis de Bogotá: `WHERE departamento = 'Bogotá' AND kg_netos > 0`. La variable respuesta del trabajo es `log(usd_por_kg)`. Las tablas base y sus relaciones están en `informe/er_diagrama.png` y `docs/diccionario_datos.md`.

**Python** (SQLAlchemy, con parámetros, nunca f-strings):
```python
import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

load_dotenv()
engine = create_engine(URL.create("mysql+pymysql", username="estudiante",
                                  password=os.getenv("MYSQL_CLAVE"), host="localhost",
                                  port=3306, database="exportaciones"))
df = pd.read_sql(text("SELECT * FROM v_exportacion_detalle "
                      "WHERE departamento = :d AND kg_netos > 0"), engine, params={"d": "Bogotá"})
# ... modelo ...
resultado.to_sql("py_predicciones", engine, if_exists="replace", index=False)
engine.dispose()
```

**R** (DBI y RMariaDB; la clave va en `.Renviron` como `MYSQL_CLAVE=...`):
```r
library(DBI)
con <- dbConnect(RMariaDB::MariaDB(), host = "localhost", port = 3306,
                 user = "estudiante", password = Sys.getenv("MYSQL_CLAVE"),
                 dbname = "exportaciones", bigint = "integer")
datos <- dbGetQuery(con, "SELECT * FROM v_exportacion_detalle WHERE departamento = ? AND kg_netos > 0",
                    params = list("Bogotá"))
# ... análisis ...
dbWriteTable(con, "r_coeficientes", coeficientes, overwrite = TRUE)
dbDisconnect(con)
```

**Power BI.** Obtener datos → MySQL (si lo pide, instalar MySQL Connector/NET). Servidor `localhost`, base `exportaciones`, usuario `powerbi_lector` con la clave del paso 4. Modo importar. Para el modelo en estrella: hechos `exportacion`; dimensiones `tiempo`, `pais`, `partida` (con `capitulo`), `ciiu`, `nivel_tecnologico`, `departamento` y `tipo_exportacion`. La vista sirve para páginas rápidas. Para la página de modelos, importar las tablas `r_*` y `py_*`. Para la página de control de fuentes, `control_fuentes`.

**Reglas para escribir resultados**
- Solo se escribe en tablas nuevas con prefijo: `r_` para resultados de R y `py_` para los de Python. Nunca se modifican las tablas base ni la vista.
- Toda tabla de predicciones debe incluir `id_exportacion`, para poder relacionarla con `exportacion` en Power BI.
- Usar `if_exists="replace"` (Python) o `overwrite = TRUE` (R), para poder repetir el flujo sin duplicar.
- Semillas fijas (`random_state=2026` en Python, `set.seed(2026)` en R).
- Ninguna clave en el código ni en el repositorio: siempre `.env` o `.Renviron`.

## 3. Trabajo en equipo con Git
- Primera vez: `git clone <URL del repositorio>`.
- Antes de empezar a trabajar: `git pull`.
- Al terminar una pieza: `git add <archivos>`, `git commit -m "mensaje claro"` y `git push`.
- Cada integrante trabaja en su carpeta (`R/`, `python/`, `powerbi/`, `informe/`) para evitar conflictos. Todos deben tener commits propios.
- No subir `.env`, el XLSX ni claves. El `.gitignore` ya los excluye.

## 4. Carpetas
`datos/` fuentes y catálogo de regiones · `sql/` scripts · `python/` carga y modelos · `R/` análisis · `powerbi/` tablero · `informe/` diagrama y texto · `docs/` diccionario.

## 5. Fuente y licencia
Datos abiertos de Bogotá, licencia CC BY-NC-SA 4.0: uso no comercial, con atribución y la misma licencia. Fuente primaria: DIAN; publica la Secretaría Distrital de Desarrollo Económico (SDDE). La ficha técnica está en la primera hoja del archivo.
