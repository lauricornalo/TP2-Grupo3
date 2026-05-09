-- ============================================================
-- Proyecto:     CentroMás Data Warehouse
-- Archivo:      01_crear_dw.sql
-- Descripción:  Creación de la base de datos CentroMas_DW
-- Equipo:       Grupo 3
-- Fecha:        2026-05-07
-- ============================================================

-- Crea la base de datos solo si no existe (idempotente)
IF NOT EXISTS (
    SELECT name
    FROM sys.databases
    WHERE name = N'CentroMas_DW'
)
BEGIN
    CREATE DATABASE CentroMas_DW;
END
GO

USE CentroMas_DW;
GO

-- ============================================================
-- 2. ELIMINACIÓN DE OBJETOS EXISTENTES
--    Se eliminan en orden inverso a las dependencias:
--    primero la Tabla de Hechos, luego las Dimensiones.
-- ============================================================

-- 2.1 Eliminar restricciones de clave foránea de Fact_Venta (si existen)
--     Esto permite eliminar las tablas dimensión sin conflictos de FK.
IF OBJECT_ID('dbo.Fact_Venta', 'U') IS NOT NULL
BEGIN
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_Fact_Venta_Tiempo'   AND parent_object_id = OBJECT_ID('dbo.Fact_Venta'))
        ALTER TABLE dbo.Fact_Venta DROP CONSTRAINT FK_Fact_Venta_Tiempo;

    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_Fact_Venta_Cliente'  AND parent_object_id = OBJECT_ID('dbo.Fact_Venta'))
        ALTER TABLE dbo.Fact_Venta DROP CONSTRAINT FK_Fact_Venta_Cliente;

    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_Fact_Venta_Producto' AND parent_object_id = OBJECT_ID('dbo.Fact_Venta'))
        ALTER TABLE dbo.Fact_Venta DROP CONSTRAINT FK_Fact_Venta_Producto;

    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'FK_Fact_Venta_Sucursal' AND parent_object_id = OBJECT_ID('dbo.Fact_Venta'))
        ALTER TABLE dbo.Fact_Venta DROP CONSTRAINT FK_Fact_Venta_Sucursal;
END
GO

-- 2.2 Eliminar tablas en orden seguro (Hechos primero, luego Dimensiones)
DROP TABLE IF EXISTS dbo.Fact_Venta;
DROP TABLE IF EXISTS dbo.Dim_Cliente;
DROP TABLE IF EXISTS dbo.Dim_Producto;
DROP TABLE IF EXISTS dbo.Dim_Sucursal;
DROP TABLE IF EXISTS dbo.Dim_Tiempo;
GO

-- ============================================================
-- 3. CREACIÓN DE TABLAS DE DIMENSIONES
-- ============================================================

-- Dimensión Tiempo
CREATE TABLE dbo.Dim_Tiempo (
    sk_tiempo       INT          PRIMARY KEY,   -- Clave subrogada sin IDENTITY (Ej: formato YYYYMMDD como 20260412)
    fecha_completa  DATE         NOT NULL,
    dia_nro         INT          NOT NULL,
    dia_nombre      VARCHAR(20)  NOT NULL,
    mes_nro         INT          NOT NULL,
    temporada       VARCHAR(20)  NOT NULL,
    anio            INT          NOT NULL
);
GO

-- Dimensión Sucursal (incluye columnas para SCD Tipo 2)
CREATE TABLE dbo.Dim_Sucursal (
    sk_sucursal             INT IDENTITY(1,1) PRIMARY KEY,
    id_sucursal_origen      INT             NOT NULL,   -- store_id del sistema fuente (solo referencia)
    superficie_m2           DECIMAL(10,2)   NOT NULL,
    ciudad_sucursal         VARCHAR(100)    NOT NULL,
    provincia_sucursal      VARCHAR(50)     NOT NULL,

    -- Columnas SCD
    fecha_inicio            DATE            NOT NULL,
    fecha_fin               DATE            NULL,
    es_actual               BIT             NOT NULL DEFAULT 1   -- 1 (True) para el registro vigente
);
GO

-- Dimensión Producto (incluye columnas para SCD Tipo 2)
CREATE TABLE dbo.Dim_Producto (
    sk_producto             INT IDENTITY(1,1) PRIMARY KEY,
    id_producto_origen      INT             NOT NULL,   -- product_id del sistema fuente (solo referencia)
    producto_nombre         VARCHAR(150)    NOT NULL,
    marca_nombre            VARCHAR(100)    NOT NULL,
    categoria_nombre        VARCHAR(100)    NOT NULL,
    costo_unidad            DECIMAL(12,2)   NOT NULL,
    precio_lista            DECIMAL(12,2)   NOT NULL,

    -- Columnas SCD
    fecha_inicio            DATE            NOT NULL,
    fecha_fin               DATE            NULL,
    es_actual               BIT             NOT NULL DEFAULT 1
);
GO

-- Dimensión Cliente (incluye columnas para SCD Tipo 2 y tratamiento de nulos)
CREATE TABLE dbo.Dim_Cliente (
    sk_cliente              INT IDENTITY(1,1) PRIMARY KEY,
    id_cliente_origen       INT             NOT NULL,   -- customer_id del sistema fuente (solo referencia)
    genero                  VARCHAR(20)     NOT NULL DEFAULT 'No Informado',
    edad                    INT             NULL,
    tipo_cliente            VARCHAR(50)     NOT NULL,
    ciudad_cliente          VARCHAR(100)    NOT NULL DEFAULT 'No Informado',
    provincia_cliente       VARCHAR(100)    NOT NULL DEFAULT 'No Informado',

    -- Columnas SCD
    fecha_inicio            DATE            NOT NULL,
    fecha_fin               DATE            NULL,
    es_actual               BIT             NOT NULL DEFAULT 1
);
GO

-- ============================================================
-- 4. CREACIÓN DE LA TABLA DE HECHOS
-- ============================================================

CREATE TABLE dbo.Fact_Venta (
    sk_venta            INT IDENTITY(1,1) PRIMARY KEY,

    -- Claves Foráneas (FK) hacia las dimensiones
    sk_tiempo           INT             NOT NULL,
    sk_cliente          INT             NOT NULL,
    sk_producto         INT             NOT NULL,
    sk_sucursal         INT             NOT NULL,

    -- Dimensión Degenerada
    nro_ticket          INT             NOT NULL,

    -- Métricas Aditivas
    cantidad_vendida    INT             NOT NULL CHECK (cantidad_vendida > 0),
    precio_unitario     DECIMAL(12,2)   NOT NULL,
    descuento_aplicado  DECIMAL(12,2)   NOT NULL DEFAULT 0,
    monto_bruto         AS (cantidad_vendida * precio_unitario)                             PERSISTED,
    monto_neto          AS (cantidad_vendida * precio_unitario - descuento_aplicado)        PERSISTED,

    -- Restricciones de Integridad Referencial
    CONSTRAINT FK_Fact_Venta_Tiempo    FOREIGN KEY (sk_tiempo)    REFERENCES dbo.Dim_Tiempo(sk_tiempo),
    CONSTRAINT FK_Fact_Venta_Cliente   FOREIGN KEY (sk_cliente)   REFERENCES dbo.Dim_Cliente(sk_cliente),
    CONSTRAINT FK_Fact_Venta_Producto  FOREIGN KEY (sk_producto)  REFERENCES dbo.Dim_Producto(sk_producto),
    CONSTRAINT FK_Fact_Venta_Sucursal  FOREIGN KEY (sk_sucursal)  REFERENCES dbo.Dim_Sucursal(sk_sucursal)
);
GO

