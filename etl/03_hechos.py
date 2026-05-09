"""
03_hechos.py — Carga Fact_Venta resolviendo las FK hacia las dimensiones.
Granularidad: una fila por línea de ticket (order_details).
"""
import os
import sys
import unicodedata
import pandas as pd
from datetime import datetime
from sqlalchemy import text

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from etl.db import engine_staging, engine_dw


def normalizar(s):
    s = str(s).strip().lower()
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode()


def construir_mapa_duplicados():
    """Lee alias_clientes y devuelve {customer_id_duplicado: customer_id_maestro}."""
    with engine_staging.connect() as s:
        alias = pd.read_sql(
            "SELECT customer_id_duplicado, customer_id_maestro FROM dbo.alias_clientes", s
        )
    return dict(zip(
        alias["customer_id_duplicado"].astype(int),
        alias["customer_id_maestro"].astype(int),
    ))


def log_inicio(tabla):
    with engine_staging.begin() as conn:
        result = conn.execute(
            text("""
                INSERT INTO dbo.ETL_Log (tabla_destino, fecha_inicio, estado)
                OUTPUT INSERTED.id_carga
                VALUES (:t, :f, 'EN_PROCESO')
            """),
            {"t": tabla, "f": datetime.now()},
        )
        return result.fetchone()[0]


def log_fin(id_carga, insertados, rechazados, estado="OK", mensaje=None):
    with engine_staging.begin() as conn:
        conn.execute(
            text("""
                UPDATE dbo.ETL_Log
                SET fecha_fin = :f, registros_insertados = :i,
                    registros_rechazados = :r, estado = :e, mensaje = :m
                WHERE id_carga = :id
            """),
            {"f": datetime.now(), "i": insertados, "r": rechazados,
             "e": estado, "m": mensaje, "id": id_carga},
        )


def main():
    print("=== 03_hechos.py ===")

    # ── Leer staging ────────────────────────────────────────────────────────
    with engine_staging.connect() as s:
        orders = pd.read_sql(
            "SELECT order_id_raw, order_date_raw, store_id_raw, "
            "       customer_id_raw, promotion_id_raw "
            "FROM dbo.stg_orders", s
        )
        details = pd.read_sql(
            "SELECT order_id_raw, product_id_raw, quantity_raw, "
            "       unit_price_raw, discount_amount_raw "
            "FROM dbo.stg_order_details", s
        )
        promos = pd.read_sql(
            "SELECT promotion_id_raw, discount_pct_raw FROM dbo.stg_promotions", s
        )

    # ── Leer lookups del DW ─────────────────────────────────────────────────
    with engine_dw.connect() as d:
        dim_tiempo = pd.read_sql(
            "SELECT sk_tiempo, fecha_completa FROM dbo.Dim_Tiempo", d
        )
        dim_suc = pd.read_sql(
            "SELECT sk_sucursal, id_sucursal_origen "
            "FROM dbo.Dim_Sucursal WHERE es_actual = 1", d
        )
        dim_prod = pd.read_sql(
            "SELECT sk_producto, id_producto_origen "
            "FROM dbo.Dim_Producto WHERE es_actual = 1", d
        )
        dim_cli = pd.read_sql(
            "SELECT sk_cliente, id_cliente_origen "
            "FROM dbo.Dim_Cliente WHERE es_actual = 1", d
        )

    # ── Casteo de tipos ─────────────────────────────────────────────────────
    dup_map = construir_mapa_duplicados()

    orders["order_id"]    = pd.to_numeric(orders["order_id_raw"],    errors="coerce")
    orders["order_date"]  = pd.to_datetime(orders["order_date_raw"], errors="coerce").dt.date
    orders["store_id"]    = pd.to_numeric(orders["store_id_raw"],    errors="coerce")
    orders["customer_id"] = pd.to_numeric(orders["customer_id_raw"], errors="coerce")
    orders["promotion_id"]= pd.to_numeric(orders["promotion_id_raw"],errors="coerce")

    # Redirigir customer_ids duplicados al maestro
    orders["customer_id"] = orders["customer_id"].apply(
        lambda x: dup_map.get(int(x), int(x)) if pd.notna(x) else x
    )
    orders = orders.dropna(subset=["order_id", "order_date", "store_id", "customer_id"])

    details["order_id"]        = pd.to_numeric(details["order_id_raw"],        errors="coerce")
    details["product_id"]      = pd.to_numeric(details["product_id_raw"],      errors="coerce")
    details["quantity"]        = pd.to_numeric(details["quantity_raw"],         errors="coerce")
    details["unit_price"]      = pd.to_numeric(details["unit_price_raw"],       errors="coerce")
    details["discount_amount"] = pd.to_numeric(details["discount_amount_raw"],  errors="coerce").fillna(0)
    details = details.dropna(subset=["order_id", "product_id", "quantity", "unit_price"])
    details = details[details["quantity"] > 0]

    promos["promotion_id"] = pd.to_numeric(promos["promotion_id_raw"], errors="coerce")
    promos["discount_pct"] = pd.to_numeric(promos["discount_pct_raw"], errors="coerce").fillna(0)

    # ── Join orders + details ───────────────────────────────────────────────
    df = details.merge(orders[["order_id","order_date","store_id","customer_id","promotion_id"]],
                       on="order_id", how="inner")
    df = df.merge(promos[["promotion_id","discount_pct"]], on="promotion_id", how="left")
    df["discount_pct"] = df["discount_pct"].fillna(0)

    # sk_tiempo: convertir fecha a int YYYYMMDD
    dim_tiempo["sk_tiempo"]      = dim_tiempo["sk_tiempo"].astype(int)
    dim_tiempo["fecha_completa"] = pd.to_datetime(dim_tiempo["fecha_completa"]).dt.date
    fecha_to_sk = dict(zip(dim_tiempo["fecha_completa"], dim_tiempo["sk_tiempo"]))
    df["sk_tiempo"] = df["order_date"].map(fecha_to_sk)

    # sk_sucursal
    suc_map = dict(zip(dim_suc["id_sucursal_origen"], dim_suc["sk_sucursal"]))
    df["sk_sucursal"] = df["store_id"].map(suc_map)

    # sk_producto
    prod_map = dict(zip(dim_prod["id_producto_origen"], dim_prod["sk_producto"]))
    df["sk_producto"] = df["product_id"].map(prod_map)

    # sk_cliente
    cli_map = dict(zip(dim_cli["id_cliente_origen"], dim_cli["sk_cliente"]))
    df["sk_cliente"] = df["customer_id"].map(cli_map)

    # ── Registros sin FK → rechazados ───────────────────────────────────────
    before = len(df)
    df = df.dropna(subset=["sk_tiempo", "sk_sucursal", "sk_producto", "sk_cliente"])
    rechazados = before - len(df)
    if rechazados:
        print(f"  Advertencia: {rechazados} filas rechazadas por FK no resuelta.")

    # ── Construir Fact_Venta ─────────────────────────────────────────────────
    fact = pd.DataFrame({
        "sk_tiempo":          df["sk_tiempo"].astype(int),
        "sk_cliente":         df["sk_cliente"].astype(int),
        "sk_producto":        df["sk_producto"].astype(int),
        "sk_sucursal":        df["sk_sucursal"].astype(int),
        "nro_ticket":         df["order_id"].astype(int),
        "cantidad_vendida":   df["quantity"].apply(lambda x: max(1, int(round(x)))),
        "precio_unitario":    df["unit_price"].round(2),
        "descuento_aplicado": df["discount_amount"].round(2),
    })

    # ── Idempotencia: vaciar antes de cargar ─────────────────────────────────
    id_log = log_inicio("Fact_Venta")
    try:
        with engine_dw.begin() as conn:
            conn.execute(text("DELETE FROM dbo.Fact_Venta"))
            fact.to_sql("Fact_Venta", conn, schema="dbo",
                        if_exists="append", index=False, chunksize=5000)
        log_fin(id_log, len(fact), rechazados)
        print(f"  Fact_Venta: {len(fact)} filas insertadas, {rechazados} rechazadas.")
    except Exception as e:
        log_fin(id_log, 0, rechazados, "ERROR", str(e)[:900])
        raise

    print("=== Hechos completados ===")


if __name__ == "__main__":
    main()
