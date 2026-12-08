-- Servidor en la nube (Aiven). Primero crear en la consola los usuarios "estudiante" y "powerbi_lector"
-- (Users > Add service user), con claves propias que NO se suben al repositorio.
-- Despues, como administrador, ejecutar esto para fijar sus permisos:
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, INDEX, REFERENCES
    ON exportaciones.* TO 'estudiante'@'%';
GRANT SELECT ON exportaciones.* TO 'powerbi_lector'@'%';
FLUSH PRIVILEGES;

SHOW TABLES