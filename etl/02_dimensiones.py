"""
02_dimensiones.py — Carga las 4 dimensiones del DW desde el staging.
Incluye transformaciones, limpieza y registro en ETL_Log.
"""
import os
import sys
import re
import unicodedata
from datetime import date, datetime

import pandas as pd
from sqlalchemy import text

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from etl.db import engine_staging, engine_dw

FECHA_CARGA = date(2024, 1, 1)   # fecha de inicio para registros SCD iniciales

DIAS_ES = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves",
           4: "Viernes", 5: "Sábado", 6: "Domingo"}


# ── helpers ──────────────────────────────────────────────────────────────────

def normalizar(s):
    """Minúsculas sin acentos para comparaciones."""
    s = str(s).strip().lower()
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode()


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


# ── Dim_Tiempo ────────────────────────────────────────────────────────────────

def cargar_dim_tiempo():
    print("  Dim_Tiempo ...")
    with engine_staging.connect() as s:
        fechas = pd.read_sql(
            "SELECT DISTINCT order_date_raw FROM dbo.stg_orders", s
        )

    fechas["fecha"] = pd.to_datetime(fechas["order_date_raw"], errors="coerce").dt.date
    fechas = fechas.dropna(subset=["fecha"])

    def temporada(mes):
        if mes in (12, 1, 2):   return "Verano"
        if mes in (3, 4, 5):    return "Otoño"
        if mes in (6, 7, 8):    return "Invierno"
        return "Primavera"

    rows = []
    for f in sorted(fechas["fecha"].unique()):
        rows.append({
            "sk_tiempo":      int(f.strftime("%Y%m%d")),
            "fecha_completa": f,
            "dia_nro":        f.day,
            "dia_nombre":     DIAS_ES[f.weekday()],
            "mes_nro":        f.month,
            "temporada":      temporada(f.month),
            "anio":           f.year,
        })
    df = pd.DataFrame(rows)

    id_log = log_inicio("Dim_Tiempo")
    try:
        with engine_dw.begin() as conn:
            existing = pd.read_sql("SELECT sk_tiempo FROM dbo.Dim_Tiempo", conn)
            df = df[~df["sk_tiempo"].isin(existing["sk_tiempo"])]
            if not df.empty:
                df.to_sql("Dim_Tiempo", conn, schema="dbo",
                          if_exists="append", index=False)
        log_fin(id_log, len(df), 0)
        print(f"    {len(df)} fechas insertadas.")
    except Exception as e:
        log_fin(id_log, 0, 0, "ERROR", str(e)[:900])
        raise


# ── Dim_Sucursal ──────────────────────────────────────────────────────────────

def cargar_dim_sucursal():
    print("  Dim_Sucursal ...")
    with engine_staging.connect() as s:
        df = pd.read_sql(
            "SELECT store_id_raw, city_raw, province_raw, surface_m2_raw "
            "FROM dbo.stg_stores", s
        )

    rechazados = 0
    rows = []
    for _, r in df.iterrows():
        try:
            rows.append({
                "id_sucursal_origen": int(r["store_id_raw"]),
                "superficie_m2":      float(r["surface_m2_raw"]),
                "ciudad_sucursal":    str(r["city_raw"]).strip(),
                "provincia_sucursal": str(r["province_raw"]).strip(),
                "fecha_inicio":       FECHA_CARGA,
                "fecha_fin":          None,
                "es_actual":          True,
            })
        except (ValueError, TypeError):
            rechazados += 1

    df_out = pd.DataFrame(rows)

    id_log = log_inicio("Dim_Sucursal")
    try:
        with engine_dw.begin() as conn:
            existing = pd.read_sql(
                "SELECT id_sucursal_origen FROM dbo.Dim_Sucursal WHERE es_actual = 1", conn
            )
            df_out = df_out[~df_out["id_sucursal_origen"].isin(existing["id_sucursal_origen"])]
            if not df_out.empty:
                df_out.to_sql("Dim_Sucursal", conn, schema="dbo",
                              if_exists="append", index=False)
        log_fin(id_log, len(df_out), rechazados)
        print(f"    {len(df_out)} sucursales insertadas, {rechazados} rechazadas.")
    except Exception as e:
        log_fin(id_log, 0, rechazados, "ERROR", str(e)[:900])
        raise


# ── Dim_Producto ──────────────────────────────────────────────────────────────

def cargar_dim_producto():
    print("  Dim_Producto ...")
    with engine_staging.connect() as s:
        df = pd.read_sql(
            "SELECT product_id, product_name, category_name, "
            "       brand, unit_cost, list_price "
            "FROM dbo.stg_products_limpio", s
        )

    rechazados = 0
    rows = []
    for _, r in df.iterrows():
        try:
            rows.append({
                "id_producto_origen": int(r["product_id"]),
                "producto_nombre":    str(r["product_name"]).strip(),
                "marca_nombre":       str(r["brand"]).strip(),
                "categoria_nombre":   str(r["category_name"]).strip(),
                "costo_unidad":       float(r["unit_cost"]),
                "precio_lista":       float(r["list_price"]),
                "fecha_inicio":       FECHA_CARGA,
                "fecha_fin":          None,
                "es_actual":          True,
            })
        except (ValueError, TypeError):
            rechazados += 1

    df_out = pd.DataFrame(rows)

    id_log = log_inicio("Dim_Producto")
    try:
        with engine_dw.begin() as conn:
            existing = pd.read_sql(
                "SELECT id_producto_origen FROM dbo.Dim_Producto WHERE es_actual = 1", conn
            )
            df_out = df_out[~df_out["id_producto_origen"].isin(existing["id_producto_origen"])]
            if not df_out.empty:
                df_out.to_sql("Dim_Producto", conn, schema="dbo",
                              if_exists="append", index=False)
        log_fin(id_log, len(df_out), rechazados)
        print(f"    {len(df_out)} productos insertados, {rechazados} rechazados.")
    except Exception as e:
        log_fin(id_log, 0, rechazados, "ERROR", str(e)[:900])
        raise


# ── Dim_Cliente ───────────────────────────────────────────────────────────────

def calcular_edad(birth_date_val):
    try:
        if hasattr(birth_date_val, "year"):
            nac = birth_date_val
        else:
            nac = datetime.strptime(str(birth_date_val).strip(), "%Y-%m-%d").date()
        hoy = date(2024, 1, 1)
        return (hoy - nac).days // 365
    except Exception:
        return None


def cargar_dim_cliente():
    print("  Dim_Cliente ...")
    with engine_staging.connect() as s:
        df = pd.read_sql(
            "SELECT customer_id, customer_name, gender, "
            "       birth_date, city, province, customer_type "
            "FROM dbo.stg_customers_limpio", s
        )

    # stg_customers_limpio ya viene deduplicado desde 06_calidad_clientes.py
    rechazados = 0

    rows = []
    for _, r in df.iterrows():
        ciudad = str(r["city"]).strip() or "No Informado"
        tipo   = str(r["customer_type"]).strip() or "No Informado"
        edad   = calcular_edad(r["birth_date"])

        rows.append({
            "id_cliente_origen":  int(r["customer_id"]),
            "genero":             str(r["gender"]),
            "edad":               int(edad) if edad is not None else None,
            "tipo_cliente":       tipo,
            "ciudad_cliente":     ciudad,
            "provincia_cliente":  str(r["province"]).strip() or "No Informado",
            "fecha_inicio":       FECHA_CARGA,
            "fecha_fin":          None,
            "es_actual":          True,
        })

    df_out = pd.DataFrame(rows)

    id_log = log_inicio("Dim_Cliente")
    try:
        with engine_dw.begin() as conn:
            existing = pd.read_sql(
                "SELECT id_cliente_origen FROM dbo.Dim_Cliente WHERE es_actual = 1", conn
            )
            df_out = df_out[~df_out["id_cliente_origen"].isin(existing["id_cliente_origen"])]
            if not df_out.empty:
                df_out.to_sql("Dim_Cliente", conn, schema="dbo",
                              if_exists="append", index=False)
        log_fin(id_log, len(df_out), rechazados)
        print(f"    {len(df_out)} clientes insertados, {rechazados} duplicados omitidos.")
    except Exception as e:
        log_fin(id_log, 0, rechazados, "ERROR", str(e)[:900])
        raise


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    print("=== 02_dimensiones.py ===")
    cargar_dim_tiempo()
    cargar_dim_sucursal()
    cargar_dim_producto()
    cargar_dim_cliente()
    print("=== Dimensiones completadas ===")


if __name__ == "__main__":
    main()
