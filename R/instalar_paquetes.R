# Ejecutar una sola vez en R (no hace falta compilar nada en Windows)
paquetes <- c("DBI", "RMariaDB", "dplyr", "forcats", "ggplot2", "scales",
              "broom", "car", "lmtest", "sandwich")
faltan <- setdiff(paquetes, rownames(installed.packages()))
if (length(faltan)) install.packages(faltan)
cat("Listo. Versiones:\n")
print(sapply(paquetes, function(p) as.character(packageVersion(p))))
