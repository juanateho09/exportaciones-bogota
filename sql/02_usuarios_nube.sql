-- =====================================================================
-- 02_usuarios_nube.sql
-- Permisos de los dos usuarios del proyecto en el servidor de Aiven.
--
-- Paso previo (a mano, en la consola de Aiven): crear los usuarios
-- "estudiante" y "powerbi_lector" en Users > Add service user, cada uno con
-- su propia clave. Esas claves NO se escriben aqui ni se suben al repositorio.
--
-- Despues, con el usuario administrador, correr este script para darles
-- permisos. La idea es que cada uno tenga solo lo que necesita:
-- =====================================================================

-- "estudiante" lo usan R y Python: tiene que leer los datos y tambien escribir
-- sus resultados (tablas r_* y py_*), por eso puede crear y borrar tablas.
-- El '%' significa que se puede conectar desde cualquier computador.
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, INDEX, REFERENCES
    ON exportaciones.* TO 'estudiante'@'%';

-- "powerbi_lector" solo puede leer (SELECT). Asi, aunque alguien se equivoque en
-- Power BI, no puede danar ni cambiar los datos.
GRANT SELECT ON exportaciones.* TO 'powerbi_lector'@'%';

-- Aplica los cambios de permisos.
FLUSH PRIVILEGES;

-- Revision rapida: deberian salir las tablas del proyecto.
SHOW TABLES;
