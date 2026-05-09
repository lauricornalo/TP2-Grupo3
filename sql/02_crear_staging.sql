-- ============================================================
-- Proyecto:     CentroMás Data Warehouse
-- Archivo:      02_crear_staging.sql
-- Descripción:  Creación de la base de datos CentroMas_Staging
--               y sus tablas de aterrizaje (stg_*)
-- Equipo:       Grupo 3
-- Fecha:        2026-05-07
-- Notas:        - Todos los campos se almacenan como VARCHAR (raw)
--               - Cada tabla incluye metadata de auditoría
--               - TRUNCATE al inicio de cada corrida (tabla desechable)
--               - Si algo falla, se reprocesa sin tocar el OLTP
-- ============================================================

USE master;
GO

-- Crea la base de staging solo si no existe
IF NOT EXISTS (
    SELECT name
    FROM sys.databases
    WHERE name = N'CentroMas_Staging'
)
BEGIN
    CREATE DATABASE CentroMas_Staging;
END
GO

USE CentroMas_Staging;
GO

-- ============================================================
-- ELIMINACIÓN DE TABLAS EXISTENTES (orden sin dependencias)
-- ============================================================
DROP TABLE IF EXISTS dbo.stg_order_details;
DROP TABLE IF EXISTS dbo.stg_orders;
DROP TABLE IF EXISTS dbo.stg_promotions;
DROP TABLE IF EXISTS dbo.stg_customers;
DROP TABLE IF EXISTS dbo.stg_products;
DROP TABLE IF EXISTS dbo.stg_categories;
DROP TABLE IF EXISTS dbo.stg_stores;
GO

-- ============================================================
-- CREACIÓN DE TABLAS DE STAGING
-- ============================================================

-- Sucursales
CREATE TABLE dbo.stg_stores (
    row_id              BIGINT          IDENTITY(1,1),
    archivo_origen      VARCHAR(255)    NOT NULL,
    fecha_carga         DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    store_id_raw        VARCHAR(50),
    store_name_raw      VARCHAR(200),
    city_raw            VARCHAR(100),
    province_raw        VARCHAR(100),
    region_raw          VARCHAR(100),
    store_type_raw      VARCHAR(100),
    surface_m2_raw      VARCHAR(50),
    opening_date_raw    VARCHAR(50)
);
GO

-- Categorías
CREATE TABLE dbo.stg_categories (
    row_id              BIGINT          IDENTITY(1,1),
    archivo_origen      VARCHAR(255)    NOT NULL,
    fecha_carga         DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    category_id_raw     VARCHAR(50),
    category_name_raw   VARCHAR(200),
    category_desc_raw   VARCHAR(500)
);
GO

-- Productos
CREATE TABLE dbo.stg_products (
    row_id              BIGINT          IDENTITY(1,1),
    archivo_origen      VARCHAR(255)    NOT NULL,
    fecha_carga         DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    product_id_raw      VARCHAR(50),
    sku_raw             VARCHAR(100),
    product_name_raw    VARCHAR(200),
    category_id_raw     VARCHAR(50),
    category_name_raw   VARCHAR(200),
    brand_raw           VARCHAR(100),
    supplier_id_raw     VARCHAR(50),
    unit_raw            VARCHAR(50),
    unit_cost_raw       VARCHAR(50),
    list_price_raw      VARCHAR(50),
    active_flag_raw     VARCHAR(20)
);
GO

-- Clientes
CREATE TABLE dbo.stg_customers (
    row_id                  BIGINT          IDENTITY(1,1),
    archivo_origen          VARCHAR(255)    NOT NULL,
    fecha_carga             DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    customer_id_raw         VARCHAR(50),
    customer_code_raw       VARCHAR(100),
    customer_name_raw       VARCHAR(200),
    gender_raw              VARCHAR(50),
    birth_date_raw          VARCHAR(50),
    city_raw                VARCHAR(100),
    province_raw            VARCHAR(100),
    region_raw              VARCHAR(100),
    customer_type_raw       VARCHAR(100),
    registration_date_raw   VARCHAR(50)
);
GO

-- Promociones
CREATE TABLE dbo.stg_promotions (
    row_id              BIGINT          IDENTITY(1,1),
    archivo_origen      VARCHAR(255)    NOT NULL,
    fecha_carga         DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    promotion_id_raw    VARCHAR(50),
    promotion_name_raw  VARCHAR(200),
    discount_pct_raw    VARCHAR(50)
);
GO

-- Cabecera de ventas
CREATE TABLE dbo.stg_orders (
    row_id                  BIGINT          IDENTITY(1,1),
    archivo_origen          VARCHAR(255)    NOT NULL,
    fecha_carga             DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    order_id_raw            VARCHAR(50),
    order_number_raw        VARCHAR(100),
    order_date_raw          VARCHAR(50),
    order_time_raw          VARCHAR(50),
    store_id_raw            VARCHAR(50),
    customer_id_raw         VARCHAR(50),
    employee_id_raw         VARCHAR(50),
    payment_method_id_raw   VARCHAR(50),
    promotion_id_raw        VARCHAR(50),
    gross_amount_raw        VARCHAR(50),
    discount_amount_raw     VARCHAR(50),
    net_amount_raw          VARCHAR(50)
);
GO

-- Detalle de línea de venta
CREATE TABLE dbo.stg_order_details (
    row_id                  BIGINT          IDENTITY(1,1),
    archivo_origen          VARCHAR(255)    NOT NULL,
    fecha_carga             DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    order_detail_id_raw     VARCHAR(50),
    order_id_raw            VARCHAR(50),
    product_id_raw          VARCHAR(50),
    quantity_raw            VARCHAR(50),
    unit_price_raw          VARCHAR(50),
    discount_pct_raw        VARCHAR(50),
    gross_amount_raw        VARCHAR(50),
    discount_amount_raw     VARCHAR(50),
    net_amount_raw          VARCHAR(50)
);
GO

-- ============================================================
-- ELIMINACIÓN DE TABLAS LIMPIAS Y DE CONTROL
-- ============================================================
DROP TABLE IF EXISTS dbo.stg_order_details_limpio;
DROP TABLE IF EXISTS dbo.stg_orders_limpio;
DROP TABLE IF EXISTS dbo.stg_promotions_limpio;
DROP TABLE IF EXISTS dbo.stg_customers_limpio;
DROP TABLE IF EXISTS dbo.stg_products_limpio;
DROP TABLE IF EXISTS dbo.stg_categories_limpio;
DROP TABLE IF EXISTS dbo.stg_stores_limpio;
DROP TABLE IF EXISTS dbo.alias_clientes;
DROP TABLE IF EXISTS dbo.stg_diccionario_nombres;
GO

-- ============================================================
-- CREACIÓN DE TABLAS LIMPIAS (stg_x_limpio)
-- Misma estructura que stg_x pero con tipos correctos,
-- sin sufijo _raw y con columna flag_calidad para registros marcados.
-- ============================================================

-- Sucursales limpias
CREATE TABLE dbo.stg_stores_limpio (
    row_id          BIGINT          IDENTITY(1,1),
    fecha_carga     DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    store_id        INT,
    store_name      VARCHAR(200),
    city            VARCHAR(100),
    province        VARCHAR(100),
    region          VARCHAR(100),
    store_type      VARCHAR(100),
    surface_m2      DECIMAL(10,2),
    opening_date    DATE,
    flag_calidad    VARCHAR(100)
);
GO

-- Categorías limpias
CREATE TABLE dbo.stg_categories_limpio (
    row_id          BIGINT          IDENTITY(1,1),
    fecha_carga     DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    category_id     INT,
    category_name   VARCHAR(200),
    category_desc   VARCHAR(500),
    flag_calidad    VARCHAR(100)
);
GO

-- Productos limpios
CREATE TABLE dbo.stg_products_limpio (
    row_id          BIGINT          IDENTITY(1,1),
    fecha_carga     DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    product_id      INT,
    sku             VARCHAR(100),
    product_name    VARCHAR(200),
    category_id     INT,
    category_name   VARCHAR(200),
    brand           VARCHAR(100),
    supplier_id     INT,
    unit            VARCHAR(50),
    unit_cost       DECIMAL(12,2),
    list_price      DECIMAL(12,2),
    active_flag     VARCHAR(20),
    flag_calidad    VARCHAR(100)
);
GO

-- Clientes limpios
CREATE TABLE dbo.stg_customers_limpio (
    row_id              BIGINT          IDENTITY(1,1),
    fecha_carga         DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    customer_id         INT,
    customer_code       VARCHAR(100),
    customer_name       VARCHAR(200),
    gender              VARCHAR(50),
    birth_date          DATE,
    city                VARCHAR(100),
    province            VARCHAR(100),
    region              VARCHAR(100),
    customer_type       VARCHAR(100),
    registration_date   DATE,
    flag_calidad        VARCHAR(100)
);
GO

-- Promociones limpias
CREATE TABLE dbo.stg_promotions_limpio (
    row_id          BIGINT          IDENTITY(1,1),
    fecha_carga     DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    promotion_id    INT,
    promotion_name  VARCHAR(200),
    discount_pct    DECIMAL(5,2),
    flag_calidad    VARCHAR(100)
);
GO

-- Cabecera de ventas limpia
CREATE TABLE dbo.stg_orders_limpio (
    row_id              BIGINT          IDENTITY(1,1),
    fecha_carga         DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    order_id            INT,
    order_number        VARCHAR(100),
    order_date          DATE,
    order_time          TIME,
    store_id            INT,
    customer_id         INT,
    employee_id         INT,
    payment_method_id   INT,
    promotion_id        INT,
    gross_amount        DECIMAL(14,2),
    discount_amount     DECIMAL(14,2),
    net_amount          DECIMAL(14,2),
    flag_calidad        VARCHAR(100)
);
GO

-- Detalle de línea de venta limpio
CREATE TABLE dbo.stg_order_details_limpio (
    row_id              BIGINT          IDENTITY(1,1),
    fecha_carga         DATETIME2       NOT NULL DEFAULT SYSDATETIME(),
    order_detail_id     INT,
    order_id            INT,
    product_id          INT,
    quantity            INT,
    unit_price          DECIMAL(12,2),
    discount_pct        DECIMAL(5,2),
    gross_amount        DECIMAL(14,2),
    discount_amount     DECIMAL(14,2),
    net_amount          DECIMAL(14,2),
    flag_calidad        VARCHAR(100)
);
GO

-- Tabla de control de deduplicación de clientes
CREATE TABLE dbo.alias_clientes (
    id                    BIGINT       IDENTITY(1,1),
    fecha_carga           DATETIME2    NOT NULL DEFAULT SYSDATETIME(),
    customer_id_duplicado INT          NOT NULL,
    customer_id_maestro   INT          NOT NULL,
    nombre_cliente        VARCHAR(200),
    ciudad_cliente        VARCHAR(100)
);
GO

-- Diccionario de nombres para resolución de género (Regla 2)
CREATE TABLE dbo.stg_diccionario_nombres (
    id              INT          IDENTITY(1,1) PRIMARY KEY,
    primer_nombre   VARCHAR(100) NOT NULL,
    genero_asignado VARCHAR(50)  NOT NULL,
    CONSTRAINT uq_diccionario_nombre UNIQUE (primer_nombre)
);
GO

INSERT INTO dbo.stg_diccionario_nombres (primer_nombre, genero_asignado) VALUES
-- Masculinos
('pedro','Masculino'),('luis','Masculino'),('jorge','Masculino'),('carlos','Masculino'),
('pablo','Masculino'),('juan','Masculino'),('diego','Masculino'),('andres','Masculino'),
('matias','Masculino'),('franco','Masculino'),('nicolas','Masculino'),('sebastian','Masculino'),
('alejandro','Masculino'),('gabriel','Masculino'),('daniel','Masculino'),('martin','Masculino'),
('lucas','Masculino'),('santiago','Masculino'),('miguel','Masculino'),('jose','Masculino'),
('fernando','Masculino'),('roberto','Masculino'),('eduardo','Masculino'),('alberto','Masculino'),
('gustavo','Masculino'),('ricardo','Masculino'),('mario','Masculino'),('cristian','Masculino'),
('facundo','Masculino'),('ezequiel','Masculino'),('leandro','Masculino'),('maximiliano','Masculino'),
('ignacio','Masculino'),('federico','Masculino'),('mariano','Masculino'),('hernan','Masculino'),
('leonardo','Masculino'),('victor','Masculino'),('hugo','Masculino'),('emilio','Masculino'),
('raul','Masculino'),('oscar','Masculino'),('sergio','Masculino'),('julian','Masculino'),
('gonzalo','Masculino'),('rodrigo','Masculino'),('agustin','Masculino'),('tomas','Masculino'),
('marcos','Masculino'),('philippe','Masculino'),('hector','Masculino'),('walter','Masculino'),
('claudio','Masculino'),('marcelo','Masculino'),('ernesto','Masculino'),('ivan','Masculino'),
('ariel','Masculino'),('damian','Masculino'),('patricio','Masculino'),('esteban','Masculino'),
('german','Masculino'),('christian','Masculino'),('javier','Masculino'),('ruben','Masculino'),
('horacio','Masculino'),('nestor','Masculino'),('alfredo','Masculino'),('cesar','Masculino'),
('omar','Masculino'),('rafael','Masculino'),('manuel','Masculino'),('alan','Masculino'),
('brian','Masculino'),('kevin','Masculino'),('lautaro','Masculino'),('thiago','Masculino'),
('mateo','Masculino'),('joaquin','Masculino'),('alexis','Masculino'),
-- Femeninos
('maria','Femenino'),('laura','Femenino'),('ana','Femenino'),('sofia','Femenino'),
('carla','Femenino'),('lucia','Femenino'),('valeria','Femenino'),('fatima','Femenino'),
('andrea','Femenino'),('paula','Femenino'),('gabriela','Femenino'),('marina','Femenino'),
('florencia','Femenino'),('natalia','Femenino'),('carolina','Femenino'),('claudia','Femenino'),
('patricia','Femenino'),('silvia','Femenino'),('beatriz','Femenino'),('monica','Femenino'),
('susana','Femenino'),('veronica','Femenino'),('alejandra','Femenino'),('marcela','Femenino'),
('fernanda','Femenino'),('romina','Femenino'),('paola','Femenino'),('vanesa','Femenino'),
('sabrina','Femenino'),('lorena','Femenino'),('cecilia','Femenino'),('roxana','Femenino'),
('miriam','Femenino'),('graciela','Femenino'),('daniela','Femenino'),('camila','Femenino'),
('martina','Femenino'),('julieta','Femenino'),('valentina','Femenino'),('micaela','Femenino'),
('belen','Femenino'),('celeste','Femenino'),('noelia','Femenino'),('aldana','Femenino'),
('magali','Femenino'),('nadia','Femenino'),('brenda','Femenino'),('melina','Femenino'),
('gisela','Femenino'),('ivana','Femenino'),('norma','Femenino'),('rosa','Femenino'),
('elena','Femenino'),('teresa','Femenino'),('alicia','Femenino'),('viviana','Femenino'),
('karina','Femenino'),('soledad','Femenino'),('estela','Femenino'),('liliana','Femenino'),
('adriana','Femenino'),('mariela','Femenino'),('silvina','Femenino'),('analia','Femenino'),
('barbara','Femenino'),('virginia','Femenino'),('jessica','Femenino'),('cynthia','Femenino'),
('elizabeth','Femenino'),('erica','Femenino'),('mia','Femenino'),('emma','Femenino'),
('agustina','Femenino'),('milagros','Femenino'),('ailen','Femenino'),('morena','Femenino'),
('paz','Femenino');
GO

-- ============================================================
-- TABLA DE AUDITORÍA DE CARGAS (ETL_Log)
-- No se trunca entre corridas: conserva el historial completo.
-- ============================================================
DROP TABLE IF EXISTS dbo.ETL_Log;
GO

CREATE TABLE dbo.ETL_Log (
    id_carga                INT             IDENTITY(1,1) PRIMARY KEY,
    tabla_destino           VARCHAR(100)    NOT NULL,
    fecha_inicio            DATETIME2       NOT NULL,
    fecha_fin               DATETIME2       NULL,
    registros_insertados    INT             NOT NULL DEFAULT 0,
    registros_rechazados    INT             NOT NULL DEFAULT 0,
    estado                  VARCHAR(20)     NOT NULL DEFAULT 'EN_PROCESO',
    mensaje                 VARCHAR(1000)   NULL
);
GO
