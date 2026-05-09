"""
01_staging.py — Extrae los archivos CSV y los carga en CentroMas_Staging.
- Todos los valores se guardan como VARCHAR (sin transformar).
- TRUNCATE al inicio de cada corrida (staging es desechable).
- Agrega metadata: archivo_origen y fecha_carga.
"""
import os
import sys
import pandas as pd
from sqlalchemy import text

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from etl.db import engine_staging

SOURCES_DIR = os.path.join(os.path.dirname(__file__), "..", "SourcesSupermercado_ok")


def truncar_tablas():
    tablas_crudas = [
        "stg_order_details", "stg_orders", "stg_promotions",
        "stg_customers", "stg_products", "stg_categories", "stg_stores",
    ]
    tablas_limpias = [
        "stg_order_details_limpio", "stg_orders_limpio", "stg_promotions_limpio",
        "stg_customers_limpio", "stg_products_limpio", "stg_categories_limpio",
        "stg_stores_limpio",
    ]
    tablas_control = [
        "alias_clientes",
    ]
    with engine_staging.begin() as conn:
        for t in tablas_crudas + tablas_limpias + tablas_control:
            conn.execute(text(f"TRUNCATE TABLE dbo.{t}"))
    print("  Tablas de staging (crudas, limpias y control) truncadas.")


def cargar_csv(archivo_csv, tabla_stg, col_map):
    """
    archivo_csv : nombre del archivo dentro de SourcesSupermercado_ok
    tabla_stg   : nombre de la tabla destino en staging
    col_map     : dict {columna_csv: columna_raw_en_staging}
    """
    ruta = os.path.join(SOURCES_DIR, archivo_csv)
    df = pd.read_csv(ruta, encoding="utf-8", dtype=str).fillna("")

    df_stg = df.rename(columns=col_map)[list(col_map.values())]
    df_stg["archivo_origen"] = archivo_csv
    # fecha_carga tiene DEFAULT SYSDATETIME() en SQL Server; no la pasamos

    df_stg.to_sql(tabla_stg, engine_staging, schema="dbo",
                  if_exists="append", index=False)
    print(f"  {tabla_stg}: {len(df_stg)} filas cargadas desde {archivo_csv}")


def main():
    print("=== 01_staging.py ===")
    truncar_tablas()

    cargar_csv("stores.csv", "stg_stores", {
        "store_id":      "store_id_raw",
        "store_name":    "store_name_raw",
        "city":          "city_raw",
        "province":      "province_raw",
        "region":        "region_raw",
        "store_type":    "store_type_raw",
        "surface_m2":    "surface_m2_raw",
        "opening_date":  "opening_date_raw",
    })

    cargar_csv("categories.csv", "stg_categories", {
        "category_id":          "category_id_raw",
        "category_name":        "category_name_raw",
        "category_description": "category_desc_raw",
    })

    cargar_csv("products.csv", "stg_products", {
        "product_id":    "product_id_raw",
        "sku":           "sku_raw",
        "product_name":  "product_name_raw",
        "category_id":   "category_id_raw",
        "category_name": "category_name_raw",
        "brand":         "brand_raw",
        "supplier_id":   "supplier_id_raw",
        "unit":          "unit_raw",
        "unit_cost":     "unit_cost_raw",
        "list_price":    "list_price_raw",
        "active_flag":   "active_flag_raw",
    })

    cargar_csv("customers.csv", "stg_customers", {
        "customer_id":        "customer_id_raw",
        "customer_code":      "customer_code_raw",
        "customer_name":      "customer_name_raw",
        "gender":             "gender_raw",
        "birth_date":         "birth_date_raw",
        "city":               "city_raw",
        "province":           "province_raw",
        "region":             "region_raw",
        "customer_type":      "customer_type_raw",
        "registration_date":  "registration_date_raw",
    })

    cargar_csv("promotions.csv", "stg_promotions", {
        "promotion_id":    "promotion_id_raw",
        "promotion_name":  "promotion_name_raw",
        "discount_pct":    "discount_pct_raw",
    })

    cargar_csv("orders.csv", "stg_orders", {
        "order_id":           "order_id_raw",
        "order_number":       "order_number_raw",
        "order_date":         "order_date_raw",
        "order_time":         "order_time_raw",
        "store_id":           "store_id_raw",
        "customer_id":        "customer_id_raw",
        "employee_id":        "employee_id_raw",
        "payment_method_id":  "payment_method_id_raw",
        "promotion_id":       "promotion_id_raw",
        "gross_amount":       "gross_amount_raw",
        "discount_amount":    "discount_amount_raw",
        "net_amount":         "net_amount_raw",
    })

    cargar_csv("order_details.csv", "stg_order_details", {
        "order_detail_id":  "order_detail_id_raw",
        "order_id":         "order_id_raw",
        "product_id":       "product_id_raw",
        "quantity":         "quantity_raw",
        "unit_price":       "unit_price_raw",
        "discount_pct":     "discount_pct_raw",
        "gross_amount":     "gross_amount_raw",
        "discount_amount":  "discount_amount_raw",
        "net_amount":       "net_amount_raw",
    })

    print("=== Staging completado ===")


if __name__ == "__main__":
    main()
