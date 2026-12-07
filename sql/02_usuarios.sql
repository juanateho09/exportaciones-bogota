-- Ejecutar como root. Cambie CAMBIAR_CLAVE por una clave propia y no la suba al repositorio.
CREATE USER IF NOT EXISTS 'powerbi_lector'@'localhost' IDENTIFIED BY 'CAMBIAR_CLAVE';
GRANT SELECT ON exportaciones.* TO 'powerbi_lector'@'localhost';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, INDEX, REFERENCES
    ON exportaciones.* TO 'estudiante'@'localhost';
FLUSH PRIVILEGES;
