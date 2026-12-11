# Guia: conectar R con el servidor MySQL del equipo

## 1. Paquetes (una sola vez)
En R o RStudio:
```r
source("R/instalar_paquetes.R")
```
Instala: `DBI`, `RMariaDB` (conexion a MySQL), `dplyr`, `forcats`, `ggplot2`, `scales` (datos y graficos), `broom`, `car`, `lmtest`, `sandwich` (pruebas y regresion).

## 2. Credenciales en `.Renviron` (nunca en el codigo)
1. En R: `file.edit("~/.Renviron")` (en Windows se abre `Documentos/.Renviron`).
2. Escribir estas lineas con los datos que paso Juan Jose por privado (sin `<` ni `>`; la ruta entre comillas y con `/`):
```
MYSQL_CLAVE=la_clave_de_estudiante
MYSQL_HOST=el_host_de_aiven
MYSQL_PUERTO=el_puerto_de_aiven
MYSQL_SSL_CA="D:/ruta/al/proyecto/datos/ca.pem"
```
3. Guardar, dejar una linea vacia al final y **reiniciar R** (Session > Restart R). Sin reiniciar no se leen.
4. El `.Renviron` no se sube a GitHub.

## 3. Probar la conexion
```r
library(DBI)
ca <- Sys.getenv("MYSQL_SSL_CA")
con <- dbConnect(RMariaDB::MariaDB(),
                 host = Sys.getenv("MYSQL_HOST"), port = as.integer(Sys.getenv("MYSQL_PUERTO")),
                 user = "estudiante", password = Sys.getenv("MYSQL_CLAVE"),
                 dbname = "exportaciones", bigint = "integer", ssl.ca = ca)
dbGetQuery(con, "SELECT COUNT(*) AS n FROM v_exportacion_detalle")   # debe dar 177714
dbDisconnect(con)
```

## 4. Correr el analisis
Desde la raiz del proyecto (la carpeta donde esta `README.md`):
```r
setwd("D:/ruta/al/proyecto")
source("R/analisis_inferencial.R", encoding = "UTF-8")
```
o en la terminal: `Rscript R/analisis_inferencial.R`. Genera 6 graficos en `R/figuras/` y escribe en MySQL las tablas `r_coeficientes`, `r_resumen_modelo`, `r_anova`, `r_pruebas`, `r_descriptivo_nivel` y `r_ajuste` (con `id_exportacion`). Se puede repetir sin duplicar (se reemplazan).

## 5. Errores comunes
| Mensaje | Causa y solucion |
|---|---|
| `Access denied for user` | Clave mal escrita o con `<`/`>`; revisar `.Renviron` y reiniciar R |
| `Can't connect to server` / `Unknown MySQL server host` | `MYSQL_HOST` o `MYSQL_PUERTO` mal escritos |
| `SSL connection error` | `MYSQL_SSL_CA` no apunta a `datos/ca.pem` (ruta completa, con `/`) |
| `Variables vacias` (`Sys.getenv` devuelve `""`) | No se reinicio R despues de editar `.Renviron` |
| `no hay paquete llamado RMariaDB` | Correr `source("R/instalar_paquetes.R")` |
| Tildes raras en Windows | Guardar el script como UTF-8 y usar `encoding = "UTF-8"` en `source()` |
