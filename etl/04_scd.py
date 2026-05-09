"""
04_scd.py — Demuestra el manejo de Slowly Changing Dimensions.

SCD Tipo 2 ->Dim_Producto: simula un cambio de precio en un producto.
  - Se cierra el registro vigente (fecha_fin = hoy, es_actual = 0).
  - Se inserta una nueva versión con el nuevo precio.

SCD Tipo 2 ->Dim_Sucursal: simula un cambio de provincia en una sucursal.
  - Idem: cierre + nueva versión.

SCD Tipo 1 ->Dim_Cliente: actualización directa del tipo_cliente
  (sin historial: el valor anterior se sobreescribe).
"""
import os
import sys
from datetime import date
from sqlalchemy import text

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from etl.db import engine_dw

HOY = date(2024, 6, 1)   # fecha simulada del cambio


def scd2_producto():
    """
    Caso: Arroz 1kg (product_id_origen = 1) sube su precio_lista.
    """
    print("  SCD Tipo 2 — Dim_Producto (cambio de precio: Arroz 1kg) ...")
    nuevo_precio = 5200.00

    with engine_dw.begin() as conn:
        # Obtener registro vigente
        row = conn.execute(text("""
            SELECT sk_producto, id_producto_origen, producto_nombre,
                   marca_nombre, categoria_nombre, precio_lista
            FROM dbo.Dim_Producto
            WHERE id_producto_origen = 1 AND es_actual = 1
        """)).fetchone()

        if row is None:
            print("    Producto no encontrado, se omite.")
            return

        # Verificar que el precio efectivamente cambió
        if abs(float(row.precio_lista) - nuevo_precio) < 0.01:
            print("    Sin cambios, se omite.")
            return

        # Cerrar registro vigente
        conn.execute(text("""
            UPDATE dbo.Dim_Producto
            SET fecha_fin = :hoy, es_actual = 0
            WHERE sk_producto = :sk
        """), {"hoy": HOY, "sk": row.sk_producto})

        # Insertar nueva versión
        conn.execute(text("""
            INSERT INTO dbo.Dim_Producto
                (id_producto_origen, producto_nombre, marca_nombre,
                 categoria_nombre, precio_lista, fecha_inicio, fecha_fin, es_actual)
            VALUES
                (:id, :nombre, :marca, :cat, :precio, :inicio, NULL, 1)
        """), {
            "id":     row.id_producto_origen,
            "nombre": row.producto_nombre,
            "marca":  row.marca_nombre,
            "cat":    row.categoria_nombre,
            "precio": nuevo_precio,
            "inicio": HOY,
        })
        print(f"    Precio actualizado: {row.precio_lista} ->{nuevo_precio}. Historial preservado.")


def scd2_sucursal():
    """
    Caso: Sucursal 2 (Corrientes Costanera) cambia de provincia.
    """
    print("  SCD Tipo 2 — Dim_Sucursal (cambio de provincia: Sucursal 2) ...")
    nueva_provincia = "Chaco"

    with engine_dw.begin() as conn:
        row = conn.execute(text("""
            SELECT sk_sucursal, id_sucursal_origen, superficie_m2,
                   ciudad_sucursal, provincia_sucursal
            FROM dbo.Dim_Sucursal
            WHERE id_sucursal_origen = 2 AND es_actual = 1
        """)).fetchone()

        if row is None:
            print("    Sucursal no encontrada, se omite.")
            return

        if row.provincia_sucursal == nueva_provincia:
            print("    Sin cambios, se omite.")
            return

        conn.execute(text("""
            UPDATE dbo.Dim_Sucursal
            SET fecha_fin = :hoy, es_actual = 0
            WHERE sk_sucursal = :sk
        """), {"hoy": HOY, "sk": row.sk_sucursal})

        conn.execute(text("""
            INSERT INTO dbo.Dim_Sucursal
                (id_sucursal_origen, superficie_m2, ciudad_sucursal,
                 provincia_sucursal, fecha_inicio, fecha_fin, es_actual)
            VALUES (:id, :sup, :ciudad, :prov, :inicio, NULL, 1)
        """), {
            "id":     row.id_sucursal_origen,
            "sup":    row.superficie_m2,
            "ciudad": row.ciudad_sucursal,
            "prov":   nueva_provincia,
            "inicio": HOY,
        })
        print(f"    Provincia actualizada: {row.provincia_sucursal} ->{nueva_provincia}. Historial preservado.")


def scd1_cliente():
    """
    Caso: Cliente 5 (customer_id_origen = 5) cambia de tipo_cliente.
    SCD Tipo 1: se sobreescribe sin guardar historial.
    """
    print("  SCD Tipo 1 — Dim_Cliente (cambio de tipo_cliente: cliente 5) ...")
    nuevo_tipo = "Empresa"

    with engine_dw.begin() as conn:
        row = conn.execute(text("""
            SELECT sk_cliente, tipo_cliente
            FROM dbo.Dim_Cliente
            WHERE id_cliente_origen = 5 AND es_actual = 1
        """)).fetchone()

        if row is None:
            print("    Cliente no encontrado, se omite.")
            return

        if row.tipo_cliente == nuevo_tipo:
            print("    Sin cambios, se omite.")
            return

        conn.execute(text("""
            UPDATE dbo.Dim_Cliente
            SET tipo_cliente = :tipo
            WHERE sk_cliente = :sk
        """), {"tipo": nuevo_tipo, "sk": row.sk_cliente})

        print(f"    tipo_cliente actualizado: {row.tipo_cliente} ->{nuevo_tipo} (sin historial, SCD Tipo 1).")


def main():
    print("=== 04_scd.py ===")
    scd2_producto()
    scd2_sucursal()
    scd1_cliente()
    print("=== SCD completado ===")


if __name__ == "__main__":
    main()
