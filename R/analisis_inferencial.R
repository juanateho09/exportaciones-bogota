# Analisis inferencial en R - exportaciones de Bogota (enero a agosto de 2026)
# Pregunta: que factores se asocian con el valor FOB por kilogramo (nivel tecnologico, sector, region de destino, mes)?
# Ejecutar desde la raiz del proyecto: Rscript R/analisis_inferencial.R   (o source() en RStudio)

library(DBI)
library(dplyr)
library(forcats)
library(ggplot2)
library(scales)
library(broom)
library(car)
library(lmtest)
library(sandwich)

set.seed(2026)
dir.create("R/figuras", showWarnings = FALSE, recursive = TRUE)
fuente <- "Fuente: BD Exportaciones 2026 (DIAN, SDDE). Bogotá, enero a agosto de 2026."

# 1. Conexion (clave y servidor en .Renviron, nunca en el codigo)
ca <- Sys.getenv("MYSQL_SSL_CA")
con <- dbConnect(RMariaDB::MariaDB(),
                 host = Sys.getenv("MYSQL_HOST", "localhost"),
                 port = as.integer(Sys.getenv("MYSQL_PUERTO", "3306")),
                 user = Sys.getenv("MYSQL_USUARIO", "estudiante"),
                 password = Sys.getenv("MYSQL_CLAVE"),
                 dbname = "exportaciones", bigint = "integer",
                 ssl.ca = if (nzchar(ca)) ca else NULL)
# CONEXION_FIN

# 2. Datos: Bogota, con kg y FOB positivos
datos <- dbGetQuery(con,
  "SELECT id_exportacion, mes, pais, region, id_ciiu, nivel_tecnologico,
          dolares_fob, kg_netos, usd_por_kg
   FROM v_exportacion_detalle
   WHERE departamento = ? AND kg_netos > 0 AND dolares_fob > 0",
  params = list("Bogotá"))

datos <- datos |>
  mutate(y = log(usd_por_kg),
         sector = substr(id_ciiu, 1, 2),                                   # division CIIU
         sector = fct_infreq(fct_lump_min(factor(sector), 100, other_level = "Otros sectores")),
         nivel_tecnologico = fct_infreq(factor(nivel_tecnologico)),         # referencia: el mas frecuente
         region = fct_infreq(factor(region)),
         mes = factor(mes))
cat("Registros de Bogota analizados:", nrow(datos), "\n")

# 3. Descriptivo
descriptivo <- datos |>
  group_by(nivel_tecnologico) |>
  summarise(n = n(), mediana_usd_kg = median(usd_por_kg),
            media_log = mean(y), sd_log = sd(y), .groups = "drop") |>
  mutate(nivel_tecnologico = as.character(nivel_tecnologico))
print(descriptivo)

# 4. Graficos (ggplot2)
tema <- theme_minimal(base_size = 12) + theme(plot.caption = element_text(size = 8, hjust = 0))

g1 <- ggplot(datos, aes(y)) +
  geom_histogram(bins = 60, fill = "#2b6c9e", colour = "white") +
  labs(title = "Distribución del valor FOB por kilogramo (escala logarítmica)",
       x = "log(USD por kg)", y = "Número de registros", caption = fuente) + tema
ggsave("R/figuras/g1_distribucion_log_usd_kg.png", g1, width = 8, height = 5, dpi = 200, bg = "white")

g2 <- ggplot(datos, aes(x = fct_reorder(nivel_tecnologico, y, median), y = y)) +
  geom_boxplot(fill = "#9ecae1", outlier.alpha = 0.2) + coord_flip() +
  labs(title = "Valor por kilogramo según nivel tecnológico",
       x = NULL, y = "log(USD por kg)", caption = fuente) + tema
ggsave("R/figuras/g2_nivel_tecnologico.png", g2, width = 8, height = 5, dpi = 200, bg = "white")

por_mes <- datos |> group_by(mes) |> summarise(mediana = median(usd_por_kg), n = n(), .groups = "drop")
g3 <- ggplot(por_mes, aes(as.integer(as.character(mes)), mediana)) +
  geom_line(colour = "#2b6c9e") + geom_point(aes(size = n), colour = "#2b6c9e") +
  scale_x_continuous(breaks = 1:8, labels = c("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago")) +
  scale_y_continuous(labels = label_number(accuracy = 0.1)) +
  labs(title = "Mediana mensual del valor por kilogramo", x = "Mes de 2026",
       y = "Mediana (USD por kg)", size = "Registros", caption = fuente) + tema
ggsave("R/figuras/g3_mes.png", g3, width = 8, height = 5, dpi = 200, bg = "white")

g4 <- ggplot(datos, aes(x = fct_reorder(region, y, median), y = y)) +
  geom_boxplot(fill = "#a1d99b", outlier.alpha = 0.2) + coord_flip() +
  labs(title = "Valor por kilogramo según región de destino",
       x = NULL, y = "log(USD por kg)", caption = fuente) + tema
ggsave("R/figuras/g4_region.png", g4, width = 8, height = 5, dpi = 200, bg = "white")

# 5. Pruebas de hipotesis sobre nivel tecnologico
kw <- kruskal.test(y ~ nivel_tecnologico, data = datos)
welch <- oneway.test(y ~ nivel_tecnologico, data = datos, var.equal = FALSE)
lev <- leveneTest(y ~ nivel_tecnologico, data = datos)
pruebas <- tibble(
  prueba = c("Kruskal-Wallis (y por nivel tecnologico)", "ANOVA de Welch (y por nivel tecnologico)",
             "Levene (igualdad de varianzas por nivel)"),
  estadistico = c(unname(kw$statistic), unname(welch$statistic), lev$`F value`[1]),
  gl = c(unname(kw$parameter), unname(welch$parameter[1]), lev$Df[1]),
  valor_p = c(kw$p.value, welch$p.value, lev$`Pr(>F)`[1]))
print(pruebas)

# 6. Regresion lineal: log(USD/kg) ~ nivel + sector + region + mes
modelo <- lm(y ~ nivel_tecnologico + sector + region + mes, data = datos)
vc <- vcovHC(modelo, type = "HC3")                      # errores estandar robustos
ct <- coeftest(modelo, vcov. = vc)
ci <- coefci(modelo, vcov. = vc)
coeficientes <- tibble(termino = rownames(ct), estimacion = ct[, 1], error_est_hc3 = ct[, 2],
                       estadistico_t = ct[, 3], valor_p = ct[, 4],
                       ic95_inf = ci[, 1], ic95_sup = ci[, 2]) |>
  mutate(efecto_pct = 100 * (exp(estimacion) - 1))
print(as.data.frame(coeficientes |> filter(valor_p < 0.05) |> arrange(valor_p) |> head(15)))

resumen <- glance(modelo)
anova_tipo2 <- Anova(modelo, type = 2, white.adjust = "hc3")   # F robusta por variable
anova_tab <- tibble(variable = rownames(anova_tipo2), gl = anova_tipo2$Df,
                    estadistico_f = anova_tipo2$F, valor_p = anova_tipo2$`Pr(>F)`) |>
  filter(variable != "Residuals")

# 7. Supuestos del modelo
ajuste <- tibble(id_exportacion = datos$id_exportacion, y = datos$y,
                 ajustado = fitted(modelo), residuo = resid(modelo))
bp <- bptest(modelo)
sh <- shapiro.test(sample(ajuste$residuo, 5000))
vif <- as.data.frame(vif(modelo))
supuestos <- tibble(
  prueba = c("Breusch-Pagan (homocedasticidad)", "Shapiro-Wilk (normalidad, muestra de 5000 residuos)",
             "GVIF^(1/(2*gl)) maximo (multicolinealidad)"),
  estadistico = c(unname(bp$statistic), unname(sh$statistic), max(vif[["GVIF^(1/(2*Df))"]])),
  valor_p = c(bp$p.value, sh$p.value, NA))
print(supuestos)

g5 <- ggplot(ajuste, aes(ajustado, residuo)) +
  geom_point(alpha = 0.15, size = 0.8, colour = "#2b6c9e") + geom_hline(yintercept = 0, colour = "red") +
  labs(title = "Residuos frente a valores ajustados", x = "Valor ajustado de log(USD por kg)",
       y = "Residuo", caption = fuente) + tema
ggsave("R/figuras/g5_residuos_vs_ajustados.png", g5, width = 8, height = 5, dpi = 200, bg = "white")

g6 <- ggplot(ajuste, aes(sample = residuo)) + stat_qq(alpha = 0.3, size = 0.8) + stat_qq_line(colour = "red") +
  labs(title = "Gráfico cuantil-cuantil de los residuos", x = "Cuantiles teóricos",
       y = "Cuantiles de los residuos", caption = fuente) + tema
ggsave("R/figuras/g6_qq_residuos.png", g6, width = 8, height = 5, dpi = 200, bg = "white")

# 8. Escribir resultados en MySQL (tablas con prefijo r_; se reemplazan en cada ejecucion)
resumen_modelo <- tibble(n = nobs(modelo), r2 = resumen$r.squared, r2_ajustado = resumen$adj.r.squared,
                         sigma = resumen$sigma, gl_residual = resumen$df.residual)
# Aiven exige llave primaria en toda tabla: se crea la tabla con SQL y luego se agregan las filas
escribir <- function(con, nombre, df, pk = NULL) {
  df <- as.data.frame(df)
  tipo <- vapply(df, function(x) if (is.integer(x)) "BIGINT" else if (is.numeric(x)) "DOUBLE" else "VARCHAR(255)", "")
  cols <- paste0("`", names(df), "` ", tipo, ifelse(names(df) %in% pk, " NOT NULL", ""), collapse = ", ")
  llave <- if (is.null(pk)) "`id_fila` INT AUTO_INCREMENT PRIMARY KEY, " else ""
  fin <- if (is.null(pk)) "" else paste0(", PRIMARY KEY (`", paste(pk, collapse = "`, `"), "`)")
  dbExecute(con, paste0("DROP TABLE IF EXISTS `", nombre, "`"))
  dbExecute(con, paste0("CREATE TABLE `", nombre, "` (", llave, cols, fin, ")"))
  dbAppendTable(con, nombre, df)
}
escribir(con, "r_coeficientes", coeficientes)
escribir(con, "r_resumen_modelo", resumen_modelo)
escribir(con, "r_anova", anova_tab)
escribir(con, "r_pruebas", bind_rows(
  pruebas |> rename(estadistico_prueba = estadistico),
  supuestos |> mutate(gl = NA_real_) |> rename(estadistico_prueba = estadistico)))
escribir(con, "r_descriptivo_nivel", descriptivo)
escribir(con, "r_ajuste", mutate(ajuste, id_exportacion = as.integer(id_exportacion)), pk = "id_exportacion")
dbDisconnect(con)

cat(sprintf("\nR2 = %.3f | R2 ajustado = %.3f | n = %d\n",
            resumen_modelo$r2, resumen_modelo$r2_ajustado, resumen_modelo$n))
cat("Tablas escritas: r_coeficientes, r_resumen_modelo, r_anova, r_pruebas, r_descriptivo_nivel, r_ajuste\n")
