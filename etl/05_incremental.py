"""
05_incremental.py — Carga incremental de nuevos tickets.

Simula la llegada de ventas nuevas (enero 2025) que no estaban en la
carga inicial (2024). Solo inserta registros cuyo nro_ticket no existe
ya en Fact_Venta.
"""
import os
import sys
import pandas as pd
from datetime import date, datetime
from sqlalchemy import text

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from etl.db import engine_dw

NUEVAS_VENTAS = [
    # (order_id, order_date, store_id_origen, customer_id_origen,
    #  product_id_origen, quantity, unit_price, discount_amount)
    (9000, date(2025, 1, 3), 1, 10, 1, 2, 4800.00, 0.00),
    (9000, date(2025, 1, 3), 1, 10, 5, 1, 5700.00, 0.00),
    (9001, date(2025, 1, 5), 3, 25, 7, 3, 6100.00, 610.00),
    (9002, date(2025, 1, 8), 2, 42, 12, 2, 5100.00, 0.00),
]


def main():
    print("=== 05_incremental.py ===")

    # ── Leer lookups del DW ────────────────────────────────────────────────
    with engine_dw.connect() as conn:
        dim_tiempo = pd.read_sql("SELECT sk_tiempo, fecha_completa FROM dbo.Dim_Tiempo", conn)
        dim_suc    = pd.read_sql("SELECT sk_sucursal, id_sucursal_origen FROM dbo.Dim_Sucursal WHERE es_actual=1", conn)
        dim_prod   = pd.read_sql("SELECT sk_producto, id_producto_origen FROM dbo.Dim_Producto WHERE es_actual=1", conn)
        dim_cli    = pd.read_sql("SELECT sk_cliente, id_cliente_origen FROM dbo.Dim_Cliente WHERE es_actual=1", conn)
        tickets_existentes = set(
            pd.read_sql("SELECT DISTINCT nro_ticket FROM dbo.Fact_Venta", conn)["nro_ticket"].astype(int)
        )

    dim_tiempo["fecha_completa"] = pd.to_datetime(dim_tiempo["fecha_completa"]).dt.date
    fecha_to_sk = dict(zip(dim_tiempo["fecha_completa"], dim_tiempo["sk_tiempo"].astype(int)))
    suc_map  = dict(zip(dim_suc["id_sucursal_origen"],  dim_suc["sk_sucursal"].astype(int)))
    prod_map = dict(zip(dim_prod["id_producto_origen"], dim_prod["sk_producto"].astype(int)))
    cli_map  = dict(zip(dim_cli["id_cliente_origen"],   dim_cli["sk_cliente"].astype(int)))

    nuevas_fechas = {r[1] for r in NUEVAS_VENTAS if r[1] not in fecha_to_sk}

    # ── Agregar fechas nuevas a Dim_Tiempo si hacen falta ─────────────────
    if nuevas_fechas:
        def temporada(m):
            return ("Verano" if m in (12,1,2) else "Otoño" if m in (3,4,5)
                    else "Invierno" if m in (6,7,8) else "Primavera")
        nuevas_rows = [
            {"sk_tiempo": int(f.strftime("%Y%m%d")), "fecha_completa": f,
             "dia_nro": f.day, "mes_nro": f.month,
             "temporada": temporada(f.month), "anio": f.year}
            for f in sorted(nuevas_fechas)
        ]
        df_nuevas = pd.DataFrame(nuevas_rows)
        with engine_dw.begin() as conn:
            df_nuevas.to_sql("Dim_Tiempo", conn, schema="dbo",
                             if_exists="append", index=False)
        for r in nuevas_rows:
            fecha_to_sk[r["fecha_completa"]] = r["sk_tiempo"]
        print(f"  {len(nuevas_rows)} fechas nuevas añadidas a Dim_Tiempo.")

    # ── Construir filas nuevas ─────────────────────────────────────────────
    rows = []
    rechazados = 0
    for order_id, fecha, store_id, cust_id, prod_id, qty, precio, desc in NUEVAS_VENTAS:
        if order_id in tickets_existentes:
            print(f"  Ticket {order_id} ya existe, se omite.")
            continue
        sk_t = fecha_to_sk.get(fecha)
        sk_s = suc_map.get(store_id)
        sk_p = prod_map.get(prod_id)
        sk_c = cli_map.get(cust_id)
        if None in (sk_t, sk_s, sk_p, sk_c):
            print(f"  Fila omitida (FK no resuelta): ticket={order_id} prod={prod_id}")
            rechazados += 1
            continue
        rows.append({
            "sk_tiempo":          sk_t,
            "sk_cliente":         sk_c,
            "sk_producto":        sk_p,
            "sk_sucursal":        sk_s,
            "nro_ticket":         order_id,
            "cantidad_vendida":   max(1, int(round(qty))),
            "precio_unitario":    round(precio, 2),
            "descuento_aplicado": round(desc, 2),
        })

    if not rows:
        print("  Sin filas nuevas para insertar.")
        return

    df = pd.DataFrame(rows)
    with engine_dw.begin() as conn:
        df.to_sql("Fact_Venta", conn, schema="dbo",
                  if_exists="append", index=False, chunksize=1000)
    print(f"  Incremental: {len(df)} filas insertadas, {rechazados} rechazadas.")
    print("=== Incremental completado ===")


if __name__ == "__main__":
    main()
