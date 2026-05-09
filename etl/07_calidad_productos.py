"""
07_calidad_productos.py — Aplica reglas de calidad sobre stg_products
y carga los resultados en stg_products_limpio.

Regla — Casteo y validación de tipos:
    product_id, category_id, supplier_id → INT.
    unit_cost, list_price → DECIMAL.
    Registros con product_id inválido → RECHAZADOS.

Regla — Precios inválidos:
    unit_cost o list_price <= 0 → flag PRECIO_INVALIDO. Se cargan de igual
    forma para no perder el producto, pero quedan marcados para revisión.

Regla 5 — Unidades incorrectas:
    PENDIENTE indicación del profesor.
    El campo unit_raw se carga tal cual hasta recibir el criterio de corrección.
"""
import os
import sys
from datetime import datetime

import pandas as pd
from sqlalchemy import text

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from etl.db import engine_staging


def _safe_int(val):
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _safe_decimal(val):
    try:
        return round(float(val), 2)
    except (ValueError, TypeError):
        return None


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
                SET fecha_fin            = :f,
                    registros_insertados = :i,
                    registros_rechazados = :r,
                    estado               = :e,
                    mensaje              = :m
                WHERE id_carga = :id
            """),
            {"f": datetime.now(), "i": insertados, "r": rechazados,
             "e": estado, "m": mensaje, "id": id_carga},
        )


def main():
    print("=== 07_calidad_productos.py ===")

    with engine_staging.connect() as s:
        df = pd.read_sql(
            "SELECT product_id_raw, sku_raw, product_name_raw, "
            "       category_id_raw, category_name_raw, brand_raw, "
            "       supplier_id_raw, unit_raw, unit_cost_raw, "
            "       list_price_raw, active_flag_raw "
            "FROM dbo.stg_products", s
        )
    print(f"  Registros leídos de stg_products: {len(df)}")

    rows       = []
    rechazados = 0
    cant_precio_invalido = 0

    for _, r in df.iterrows():
        product_id = _safe_int(r["product_id_raw"])

        # Sin product_id válido no se puede cargar al DW → RECHAZAR
        if product_id is None:
            rechazados += 1
            continue

        unit_cost  = _safe_decimal(r["unit_cost_raw"])
        list_price = _safe_decimal(r["list_price_raw"])

        # Detectar precios inválidos
        precio_invalido = (
            (unit_cost  is None or unit_cost  <= 0) or
            (list_price is None or list_price <= 0)
        )
        flag = "PRECIO_INVALIDO" if precio_invalido else None
        if precio_invalido:
            cant_precio_invalido += 1

        rows.append({
            "product_id":    product_id,
            "sku":           str(r["sku_raw"]).strip(),
            "product_name":  str(r["product_name_raw"]).strip(),
            "category_id":   _safe_int(r["category_id_raw"]),
            "category_name": str(r["category_name_raw"]).strip(),
            "brand":         str(r["brand_raw"]).strip(),
            "supplier_id":   _safe_int(r["supplier_id_raw"]),
            "unit":          str(r["unit_raw"]).strip(),
            "unit_cost":     unit_cost,
            "list_price":    list_price,
            "active_flag":   str(r["active_flag_raw"]).strip(),
            "flag_calidad":  flag,
        })

    df_clean = pd.DataFrame(rows)

    print(f"  Rechazados (product_id inválido) : {rechazados}")
    print(f"  Marcados con PRECIO_INVALIDO     : {cant_precio_invalido}")
    print(f"  Productos a cargar               : {len(df_clean)}")

    id_log = log_inicio("stg_products_limpio")
    try:
        with engine_staging.begin() as conn:
            df_clean.to_sql(
                "stg_products_limpio", conn,
                schema="dbo", if_exists="append", index=False
            )
        log_fin(id_log, len(df_clean), rechazados)
        print(f"  stg_products_limpio: {len(df_clean)} registros cargados.")
    except Exception as e:
        log_fin(id_log, 0, rechazados, "ERROR", str(e)[:900])
        raise

    print("=== Calidad productos completada ===")


if __name__ == "__main__":
    main()
