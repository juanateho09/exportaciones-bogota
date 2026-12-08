-- Base de datos del proyecto: exportaciones de Colombia por departamento de origen (DIAN, via SDDE Bogota) [version para servidor en la nube]
-- Antes: crear la base "exportaciones" desde la consola del proveedor (Databases > Create database).
-- Ejecutar como el usuario administrador del servicio. Si ya hay tablas, borrarlas primero.
USE exportaciones;

CREATE TABLE departamento (
    id_departamento SMALLINT PRIMARY KEY,
    nombre          VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE pais (
    id_pais     SMALLINT PRIMARY KEY,
    nombre      VARCHAR(200) NOT NULL,
    codigo_m49  SMALLINT NOT NULL,
    iso3        CHAR(3),
    region      VARCHAR(30) NOT NULL
);

CREATE TABLE capitulo (
    id_capitulo CHAR(2) PRIMARY KEY,
    nombre      VARCHAR(255) NOT NULL
);

CREATE TABLE partida (
    id_partida  CHAR(4) PRIMARY KEY,
    nombre      VARCHAR(1000) NOT NULL,
    id_capitulo CHAR(2) NOT NULL,
    FOREIGN KEY (id_capitulo) REFERENCES capitulo (id_capitulo)
);

CREATE TABLE ciiu (
    id_ciiu     CHAR(4) PRIMARY KEY,
    descripcion VARCHAR(255) NOT NULL
);

CREATE TABLE nivel_tecnologico (
    id_nivel TINYINT PRIMARY KEY AUTO_INCREMENT,
    nombre   VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE tipo_exportacion (
    id_tipo TINYINT PRIMARY KEY AUTO_INCREMENT,
    nombre  VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE unidad (
    id_unidad VARCHAR(5) PRIMARY KEY,
    nombre    VARCHAR(40) NOT NULL
);

CREATE TABLE tiempo (
    id_tiempo INT PRIMARY KEY,
    anio      SMALLINT NOT NULL,
    mes       TINYINT NOT NULL CHECK (mes BETWEEN 1 AND 12),
    trimestre TINYINT NOT NULL CHECK (trimestre BETWEEN 1 AND 4)
);

CREATE TABLE exportacion (
    id_exportacion  INT PRIMARY KEY AUTO_INCREMENT,
    id_tiempo       INT NOT NULL,
    id_departamento SMALLINT NOT NULL,
    id_pais         SMALLINT NOT NULL,
    id_tipo         TINYINT  NOT NULL,
    id_partida      CHAR(4)  NOT NULL,
    id_ciiu         CHAR(4)  NOT NULL,
    id_nivel        TINYINT  NOT NULL,
    id_unidad       VARCHAR(5) NOT NULL,
    dolares_fob     DOUBLE NOT NULL CHECK (dolares_fob >= 0),
    kg_netos        DOUBLE NOT NULL CHECK (kg_netos >= 0),
    cantidad        DOUBLE NOT NULL CHECK (cantidad >= 0),
    CONSTRAINT uq_exportacion UNIQUE (id_tiempo, id_departamento, id_pais, id_tipo, id_partida, id_ciiu, id_nivel, id_unidad),
    FOREIGN KEY (id_tiempo)       REFERENCES tiempo (id_tiempo),
    FOREIGN KEY (id_departamento) REFERENCES departamento (id_departamento),
    FOREIGN KEY (id_pais)         REFERENCES pais (id_pais),
    FOREIGN KEY (id_tipo)         REFERENCES tipo_exportacion (id_tipo),
    FOREIGN KEY (id_partida)      REFERENCES partida (id_partida),
    FOREIGN KEY (id_ciiu)         REFERENCES ciiu (id_ciiu),
    FOREIGN KEY (id_nivel)        REFERENCES nivel_tecnologico (id_nivel),
    FOREIGN KEY (id_unidad)       REFERENCES unidad (id_unidad)
);

CREATE INDEX ix_exp_departamento ON exportacion (id_departamento);
CREATE INDEX ix_exp_pais         ON exportacion (id_pais);
CREATE INDEX ix_exp_nivel        ON exportacion (id_nivel);

CREATE TABLE control_fuentes (
    id_control           INT PRIMARY KEY AUTO_INCREMENT,
    fuente               VARCHAR(120) NOT NULL,
    archivo              VARCHAR(200) NOT NULL,
    filas_leidas         INT NOT NULL,
    filas_cargadas       INT NOT NULL,
    filas_excluidas      INT NOT NULL,
    motivo_exclusion     VARCHAR(255),
    actualizacion_fuente VARCHAR(60),
    fecha_carga          DATETIME NOT NULL
);

CREATE VIEW v_exportacion_detalle AS
SELECT e.id_exportacion, t.anio, t.mes, t.trimestre,
       d.nombre AS departamento, p.nombre AS pais, p.region,
       te.nombre AS tipo_exportacion, c.id_capitulo, c.nombre AS capitulo,
       pa.id_partida, pa.nombre AS partida, ci.id_ciiu, ci.descripcion AS ciiu,
       n.nombre AS nivel_tecnologico, u.nombre AS unidad,
       e.dolares_fob, e.kg_netos, e.cantidad,
       CASE WHEN e.kg_netos > 0 THEN e.dolares_fob / e.kg_netos END AS usd_por_kg
FROM exportacion e
JOIN tiempo t            ON t.id_tiempo = e.id_tiempo
JOIN departamento d      ON d.id_departamento = e.id_departamento
JOIN pais p              ON p.id_pais = e.id_pais
JOIN tipo_exportacion te ON te.id_tipo = e.id_tipo
JOIN partida pa          ON pa.id_partida = e.id_partida
JOIN capitulo c          ON c.id_capitulo = pa.id_capitulo
JOIN ciiu ci             ON ci.id_ciiu = e.id_ciiu
JOIN nivel_tecnologico n ON n.id_nivel = e.id_nivel
JOIN unidad u            ON u.id_unidad = e.id_unidad;
