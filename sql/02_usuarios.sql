-- Ejecutar como root. Cambie las dos claves por claves propias y no suba esta version editada al repositorio.
-- Si el usuario ya existe, CREATE USER IF NOT EXISTS no cambia su clave.
CREATE USER IF NOT EXISTS 'estudiante'@'localhost' IDENTIFIED BY 'CAMBIAR_CLAVE_ESTUDIANTE';
CREATE USER IF NOT EXISTS 'powerbi_lector'@'localhost' IDENTIFIED BY 'CAMBIAR_CLAVE_LECTOR';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, INDEX, REFERENCES
    ON exportaciones.* TO 'estudiante'@'localhost';
GRANT SELECT ON exportaciones.* TO 'powerbi_lector'@'localhost';
FLUSH PRIVILEGES;
