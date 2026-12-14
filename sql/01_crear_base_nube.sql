-- =====================================================================
-- 01_crear_base_nube.sql
-- Crea todas las tablas del proyecto de exportaciones (DIAN, via SDDE Bogota).
-- Version para el servidor en la nube (Aiven).
--
-- Antes de correrlo:
--   1. En la consola de Aiven crear la base "exportaciones"
--      (Databases > Create database).
--   2. Ejecutarlo con el usuario administrador del servicio.
--   3. Si ya existen tablas, borrarlas primero (este script no lo hace).
--
-- Idea del diseno: esquema en estrella. Una tabla de hechos (exportacion)
-- con las medidas, rodeada de tablas pequenas (dimensiones) que explican
-- cada codigo. Las dimensiones se crean primero porque los hechos las
-- referencian.
-- =====================================================================
USE exportaciones;

-- ---------------------------------------------------------------------
-- Dimensiones
-- ---------------------------------------------------------------------

-- Departamento de origen de la mercancia (en el analisis nos quedamos con Bogota).
CREATE TABLE departamento (
    id_departamento SMALLINT PRIMARY KEY,
    nombre          VARCHAR(60) NOT NULL UNIQUE
);

-- Pais de destino. Ademas del codigo ALADI (id_pais) guardamos el codigo de la ONU
-- (M49) y el ISO de 3 letras, y la region (continente) que derivamos nosotros
-- porque la fuente no la trae. El nombre es largo (200) porque hay paises con
-- nombres de mas de 100 caracteres y la primera carga fallo con el VARCHAR corto.
CREATE TABLE pais (
    id_pais     SMALLINT PRIMARY KEY,
    nombre      VARCHAR(200) NOT NULL,
    codigo_m49  SMALLINT NOT NULL,
    iso3        CHAR(3),
    region      VARCHAR(30) NOT NULL
);

-- Capitulos del arancel (2 digitos). CHAR y no INT para no perder el cero
-- de la izquierda (por ejemplo "01").
CREATE TABLE capitulo (
    id_capitulo CHAR(2) PRIMARY KEY,
    nombre      VARCHAR(255) NOT NULL
);

-- Partidas arancelarias (4 digitos). Cada partida pertenece a un solo capitulo,
-- por eso el capitulo "cuelga" de la partida y no de los hechos.
-- El nombre llega a 839 caracteres en los datos reales, de ahi el 1000.
CREATE TABLE partida (
    id_partida  CHAR(4) PRIMARY KEY,
    nombre      VARCHAR(1000) NOT NULL,
    id_capitulo CHAR(2) NOT NULL,
    FOREIGN KEY (id_capitulo) REFERENCES capitulo (id_capitulo)
);

-- Sector economico (CIIU Rev. 4). Tampoco depende de la partida (en 118 partidas
-- hay mas de un CIIU), asi que va directo en los hechos.
CREATE TABLE ciiu (
    id_ciiu     CHAR(4) PRIMARY KEY,
    descripcion VARCHAR(255) NOT NULL
);

-- Nivel tecnologico. La fuente no trae codigo, asi que el id se autogenera.
-- "Sin informacion" y "Otras transacciones" quedan aqui como categorias normales.
CREATE TABLE nivel_tecnologico (
    id_nivel TINYINT PRIMARY KEY AUTO_INCREMENT,
    nombre   VARCHAR(60) NOT NULL UNIQUE
);

-- Tradicional / no tradicional, tambien con id autogenerado.
CREATE TABLE tipo_exportacion (
    id_tipo TINYINT PRIMARY KEY AUTO_INCREMENT,
    nombre  VARCHAR(30) NOT NULL UNIQUE
);

-- Unidad comercial de la cantidad (kilos, unidades, litros...).
CREATE TABLE unidad (
    id_unidad VARCHAR(5) PRIMARY KEY,
    nombre    VARCHAR(40) NOT NULL
);

-- Tiempo. La clave es anio*100 + mes (202603 = marzo de 2026): se ordena bien
-- y es facil de leer. Los CHECK evitan meses o trimestres imposibles.
CREATE TABLE tiempo (
    id_tiempo INT PRIMARY KEY,
    anio      SMALLINT NOT NULL,
    mes       TINYINT NOT NULL CHECK (mes BETWEEN 1 AND 12),
    trimestre TINYINT NOT NULL CHECK (trimestre BETWEEN 1 AND 4)
);

-- ---------------------------------------------------------------------
-- Tabla de hechos: una fila por combinacion de mes, origen, destino, tipo,
-- partida, sector, nivel tecnologico y unidad.
-- ---------------------------------------------------------------------
-- Las tres medidas son DOUBLE y no DECIMAL porque hay valores diminutos
-- (del orden de 1e-11 USD) que un DECIMAL redondearia a cero.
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
    dolares_fob     DOUBLE NOT NULL CHECK (dolares_fob >= 0),   -- valor en dolares, nunca negativo
    kg_netos        DOUBLE NOT NULL CHECK (kg_netos >= 0),      -- peso neto en kilos
    cantidad        DOUBLE NOT NULL CHECK (cantidad >= 0),
    -- Clave natural: no puede haber dos filas con la misma combinacion de dimensiones.
    -- Es lo que evita duplicados si alguien recarga el archivo por error.
    CONSTRAINT uq_exportacion UNIQUE (id_tiempo, id_departamento, id_pais, id_tipo, id_partida, id_ciiu, id_nivel, id_unidad),
    -- Claves foraneas: cada codigo debe existir en su dimension.
    FOREIGN KEY (id_tiempo)       REFERENCES tiempo (id_tiempo),
    FOREIGN KEY (id_departamento) REFERENCES departamento (id_departamento),
    FOREIGN KEY (id_pais)         REFERENCES pais (id_pais),
    FOREIGN KEY (id_tipo)         REFERENCES tipo_exportacion (id_tipo),
    FOREIGN KEY (id_partida)      REFERENCES partida (id_partida),
    FOREIGN KEY (id_ciiu)         REFERENCES ciiu (id_ciiu),
    FOREIGN KEY (id_nivel)        REFERENCES nivel_tecnologico (id_nivel),
    FOREIGN KEY (id_unidad)       REFERENCES unidad (id_unidad)
);

-- Indices en las columnas por las que mas filtramos y agrupamos (departamento,
-- pais y nivel). Aceleran las consultas del analisis.
CREATE INDEX ix_exp_departamento ON exportacion (id_departamento);
CREATE INDEX ix_exp_pais         ON exportacion (id_pais);
CREATE INDEX ix_exp_nivel        ON exportacion (id_nivel);

-- ---------------------------------------------------------------------
-- Control de fuentes: deja constancia de cada carga (cuantas filas se leyeron,
-- cuantas entraron y cuantas se descartaron). Lo muestra Power BI en su
-- ultima pagina.
-- ---------------------------------------------------------------------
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

-- ---------------------------------------------------------------------
-- Vista para el analisis: junta los hechos con todas las dimensiones.
-- R, Python y Power BI leen de aqui, asi el valor por kilo (usd_por_kg)
-- se calcula siempre igual. Si kg_netos es 0 no se divide y queda en NULL.
-- ---------------------------------------------------------------------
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
