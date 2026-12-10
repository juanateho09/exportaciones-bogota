# Proyecto final: exportaciones de Bogotá

Pregunta: ¿qué factores se asocian con el valor FOB por kilogramo de las exportaciones de Bogotá y qué tan bien se puede predecir?

Flujo: MySQL (servidor en la nube, ver 1B) guarda, R y Python leen y escriben sus resultados, Power BI solo lee. Datos: BD Exportaciones 2026 (DIAN, publicada por la Secretaría Distrital de Desarrollo Económico), enero a agosto de 2026, todos los departamentos; el análisis se centra en Bogotá (29.876 de 177.714 registros).

**Qué scripts usar según dónde esté la base**

| | Servidor compartido en la nube (Aiven) | MySQL local |
|---|---|---|
| Crear tablas | `sql/01_crear_base_nube.sql` (la base `exportaciones` ya se creó desde la consola) | `sql/01_crear_base.sql` (borra y crea la base `exportaciones`) |
| Usuarios y permisos | `sql/02_usuarios_nube.sql` (los usuarios se crean antes en la consola de Aiven) | `sql/02_usuarios.sql` (crea los usuarios con claves propias) |
| Administrador | `avnadmin` | `root` |
| Consultas | `sql/03_consultas.sql` (igual en ambos casos) | `sql/03_consultas.sql` |

Ejecutar solo la columna que corresponda. Para el trabajo del equipo se usa el servidor en la nube (sección 1B); la sección 1 es la alternativa para reproducir el proyecto en un computador propio.

## 1. Reproducir la base en un computador propio (alternativa local)
1. Instalar MySQL y Python 3.10 o superior: `pip install -r requirements.txt`.
2. El archivo `datos/bd_exportaciones2026.xlsx` (20 MB) ya viene en el repositorio, para que todos trabajen con los mismos datos. Fuente: Datos Abiertos Bogotá, dataset «Exportaciones Bogotá», descargado el 7 de diciembre de 2026 de https://datosabiertos.bogota.gov.co/dataset/e1913a71-5964-4da0-9721-3666316e0c20/resource/5e6d2211-1e13-4704-8a12-50e2cbab60a5/download/bd_exportaciones2026.xlsx . El portal reemplaza el archivo en esa misma dirección cuando actualiza los datos, por eso se guarda una copia aquí.
3. Crear la base: ejecutar `sql/01_crear_base.sql` como root (en Workbench o con `mysql -u root -p < sql/01_crear_base.sql`).
4. Crear usuarios: en `sql/02_usuarios.sql` cambiar `CAMBIAR_CLAVE_ESTUDIANTE` y `CAMBIAR_CLAVE_LECTOR` por claves propias y ejecutarlo como root. Crea `estudiante` (escribe, lo usan R y Python) y `powerbi_lector` (solo lee, lo usa Power BI). No se sube la versión con claves reales.
5. Copiar `.env.example` a `.env` y poner `MYSQL_CLAVE=` con la clave que le puso a `estudiante`. El `.env` no se sube.
6. Cargar los datos: `python python/carga_exportaciones.py`. Debe imprimir `leidas: 177714 | cargadas: 177714`.
7. Opcional: ejecutar `sql/03_consultas.sql` (consultas del proyecto).

Plan B sin servidor MySQL, solo para pruebas rápidas y no para la entrega: definir `DB_URL=sqlite:///exportaciones.db` en el `.env`.

## 1B. Servidor compartido en la nube (Aiven for MySQL)
El equipo trabaja sobre una sola base MySQL alojada en Aiven, para que las tablas `r_*` y `py_*` que escriben R y Python sean las mismas que lee Power BI. Los integrantes no instalan MySQL: solo hacen el paso B2.

**B1. Administrador (Juan José, una sola vez)**
1. En Aiven: crear un servicio MySQL, plan Developer. Esperar a que esté activo.
2. En la página del servicio: anotar `host` y `puerto`, y descargar el certificado CA (`ca.pem`) en `datos/ca.pem`.
3. En `Databases` crear la base `exportaciones`. En `Users` crear `estudiante` y `powerbi_lector` con claves propias. Las claves se entregan al equipo por un canal privado, nunca por el repositorio. La clave de `avnadmin` no se comparte.
4. Con MySQL Workbench (SSL activado y el CA cargado) y el usuario `avnadmin`: ejecutar `sql/01_crear_base_nube.sql` y luego `sql/02_usuarios_nube.sql`.
5. Cargar los datos desde el computador del administrador con los datos del paso B2 (usuario `estudiante`): `python python/carga_exportaciones.py`.

**B2. Cada integrante**
1. `pip install -r requirements.txt` y `git pull` (trae `datos/ca.pem`).
2. Copiar `.env.example` a `.env` (en R, las mismas variables en `.Renviron`) y completar:
```
MYSQL_CLAVE=<clave de estudiante>
MYSQL_HOST=<host de Aiven>
MYSQL_PUERTO=<puerto de Aiven>
MYSQL_SSL_CA=datos/ca.pem
```
3. Probar con `python python/carga_exportaciones.py` solo si se necesita recargar; en otro caso basta con la conexión de la sección 2.

En R, `MYSQL_SSL_CA` debe ser la ruta completa de `ca.pem`. En Power BI se usa el usuario `powerbi_lector`, el servidor `host:puerto` y la conexión cifrada.

## 2. Trabajar con los datos (R, Python y Power BI)
Todos leen y escriben en la misma base (sección 1B) o, si trabajan en local, en su propia copia (sección 1). Lo que cambia entre integrantes es solo la clave.

**Qué leer.** La vista `v_exportacion_detalle` trae cada registro con todas sus dimensiones y la columna `usd_por_kg` (dólares FOB / kg; vacía cuando kg = 0). Para el análisis de Bogotá: `WHERE departamento = 'Bogotá' AND kg_netos > 0`. La variable respuesta del trabajo es `log(usd_por_kg)`. Las tablas base y sus relaciones están en `informe/er_diagrama.png` y `docs/diccionario_datos.md`.

**Python** (SQLAlchemy, con parámetros, nunca f-strings):
```python
import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

load_dotenv()
ca = os.getenv("MYSQL_SSL_CA")
engine = create_engine(
    URL.create("mysql+pymysql", username="estudiante", password=os.getenv("MYSQL_CLAVE"),
               host=os.getenv("MYSQL_HOST", "localhost"), port=int(os.getenv("MYSQL_PUERTO", "3306")),
               database="exportaciones"),
    connect_args={"ssl": {"ca": ca}} if ca else {})
df = pd.read_sql(text("SELECT * FROM v_exportacion_detalle "
                      "WHERE departamento = :d AND kg_netos > 0"), engine, params={"d": "Bogotá"})
# ... modelo ...
resultado.to_sql("py_predicciones", engine, if_exists="replace", index=False)
engine.dispose()
```

**R** (DBI y RMariaDB; la clave va en `.Renviron` como `MYSQL_CLAVE=...`):
```r
library(DBI)
ca <- Sys.getenv("MYSQL_SSL_CA")
con <- dbConnect(RMariaDB::MariaDB(),
                 host = Sys.getenv("MYSQL_HOST", "localhost"),
                 port = as.integer(Sys.getenv("MYSQL_PUERTO", "3306")),
                 user = "estudiante", password = Sys.getenv("MYSQL_CLAVE"),
                 dbname = "exportaciones", bigint = "integer",
                 ssl.ca = if (nzchar(ca)) ca else NULL)
datos <- dbGetQuery(con, "SELECT * FROM v_exportacion_detalle WHERE departamento = ? AND kg_netos > 0",
                    params = list("Bogotá"))
# ... análisis ...
dbWriteTable(con, "r_coeficientes", coeficientes, overwrite = TRUE)
dbDisconnect(con)
```

**Power BI.** Obtener datos → MySQL (si lo pide, instalar MySQL Connector/NET). Servidor `localhost` (o `host:puerto` de Aiven), base `exportaciones`, usuario `powerbi_lector` con su clave. Modo importar. Para el modelo en estrella: hechos `exportacion`; dimensiones `tiempo`, `pais`, `partida` (con `capitulo`), `ciiu`, `nivel_tecnologico`, `departamento` y `tipo_exportacion`. La vista sirve para páginas rápidas. Para la página de modelos, importar las tablas `r_*` y `py_*`. Para la página de control de fuentes, `control_fuentes`.

**Reglas para escribir resultados**
- Solo se escribe en tablas nuevas con prefijo: `r_` para resultados de R y `py_` para los de Python. Nunca se modifican las tablas base ni la vista.
- Toda tabla de predicciones debe incluir `id_exportacion`, para poder relacionarla con `exportacion` en Power BI.
- Usar `if_exists="replace"` (Python) o `overwrite = TRUE` (R), para poder repetir el flujo sin duplicar.
- Semillas fijas (`random_state=2026` en Python, `set.seed(2026)` en R).
- Ninguna clave en el código ni en el repositorio: siempre `.env` o `.Renviron`.

## 2B. Modelos de Python
Con el `.env` configurado: `python python/modelos.py`. Lee `v_exportacion_detalle` (Bogotá) y reemplaza las tablas `py_metricas`, `py_predicciones` (conjunto de prueba) y `py_importancia`. Cada una tiene la columna `escenario` (con y sin tamaño del envío). Resultados en `informe/modelos_python.md`.

## 3. Trabajo en equipo con Git
- Primera vez: `git clone <URL del repositorio>`.
- Antes de empezar a trabajar: `git pull`.
- Al terminar una pieza: `git add <archivos>`, `git commit -m "mensaje claro"` y `git push`.
- Cada integrante trabaja en su carpeta (`R/`, `python/`, `powerbi/`, `informe/`) para evitar conflictos. Todos deben tener commits propios.
- No subir `.env` ni claves. El `.gitignore` ya excluye el `.env`. El XLSX y `datos/ca.pem` sí van en el repositorio.

## 4. Carpetas
`datos/` fuentes y catálogo de regiones · `sql/` scripts · `python/` carga y modelos · `R/` análisis · `powerbi/` tablero · `informe/` diagrama y texto · `docs/` diccionario.

## 5. Fuente y licencia
Datos abiertos de Bogotá, licencia CC BY-NC-SA 4.0: uso no comercial, con atribución y la misma licencia. Fuente primaria: DIAN; publica la Secretaría Distrital de Desarrollo Económico (SDDE). La ficha técnica está en la primera hoja del archivo.
