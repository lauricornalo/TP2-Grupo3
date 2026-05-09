"""
06_calidad_clientes.py — Aplica reglas de calidad sobre stg_customers
y carga los resultados en stg_customers_limpio y alias_clientes.

Regla 3 — Deduplicación (primero):
    Agrupa por (nombre + ciudad). Maestro = birth_date más antigua.
    Los duplicados se mapean en alias_clientes.

Regla 4 — Corrección de registration_date:
    Si registration_date > primera orden del maestro (consolidando
    órdenes de todos sus duplicados), se corrige. Flag: FECHAREGISTRO_CORREGIDO.

Regla 1 — Normalización de género:
    M/F → Masculino/Femenino (y variantes conocidas).

Regla 2 — Corrección de género por nombre:
    Primer nombre buscado en stg_diccionario_nombres.
    - Encontrado y distinto al original → sobreescribe (GENERO_CORREGIDO).
    - No encontrado                     → "No Definido" (GENERO_NO_DEFINIDO).
"""
import os
import sys
import unicodedata
from datetime import datetime

import pandas as pd
from sqlalchemy import text

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from etl.db import engine_staging

GENERO_MAP = {
    "m": "Masculino", "masculino": "Masculino", "masc": "Masculino", "hombre": "Masculino",
    "f": "Femenino",  "femenino":  "Femenino",  "fem":  "Femenino",  "mujer":  "Femenino",
}


def normalizar(s):
    s = str(s).strip().lower()
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode()


def _safe_int(val):
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _safe_date(val):
    try:
        return pd.to_datetime(str(val).strip(), errors="raise").date()
    except Exception:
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
    print("=== 06_calidad_clientes.py ===")

    # ── 1. Cargar datos crudos ───────────────────────────────────────────────
    with engine_staging.connect() as s:
        df = pd.read_sql(
            "SELECT customer_id_raw, customer_code_raw, customer_name_raw, gender_raw, "
            "       birth_date_raw, city_raw, province_raw, region_raw, "
            "       customer_type_raw, registration_date_raw "
            "FROM dbo.stg_customers", s
        )
        orders_raw = pd.read_sql(
            "SELECT customer_id_raw, order_date_raw FROM dbo.stg_orders", s
        )
        df_dict = pd.read_sql(
            "SELECT primer_nombre, genero_asignado FROM dbo.stg_diccionario_nombres", s
        )
    print(f"  Registros leídos de stg_customers: {len(df)}")

    df["_cid"]      = pd.to_numeric(df["customer_id_raw"], errors="coerce")
    df["_birth_dt"] = pd.to_datetime(df["birth_date_raw"], errors="coerce")

    # ── 2. Regla 3: Deduplicación ────────────────────────────────────────────
    df_sorted  = df.sort_values(["customer_name_raw", "city_raw", "_birth_dt"])
    df_masters = df_sorted.drop_duplicates(
        subset=["customer_name_raw", "city_raw"], keep="first"
    ).copy()

    # Genera alias: todos los IDs originales → ID maestro para cada grupo
    df_merge = pd.merge(
        df_sorted[["_cid", "customer_name_raw", "city_raw"]],
        df_masters[["_cid", "customer_name_raw", "city_raw"]],
        on=["customer_name_raw", "city_raw"],
        suffixes=("_orig", "_maestro"),
    )
    df_merge = df_merge[df_merge["_cid_orig"] != df_merge["_cid_maestro"]]

    alias_rows = [
        {
            "customer_id_duplicado": int(r["_cid_orig"]),
            "customer_id_maestro":   int(r["_cid_maestro"]),
            "nombre_cliente":        str(r["customer_name_raw"]).strip(),
            "ciudad_cliente":        str(r["city_raw"]).strip(),
        }
        for _, r in df_merge.iterrows()
        if pd.notna(r["_cid_orig"]) and pd.notna(r["_cid_maestro"])
    ]
    df_alias  = pd.DataFrame(alias_rows) if alias_rows else pd.DataFrame(
        columns=["customer_id_duplicado", "customer_id_maestro",
                 "nombre_cliente", "ciudad_cliente"]
    )
    alias_map = {r["customer_id_duplicado"]: r["customer_id_maestro"] for r in alias_rows}

    cant_duplicados = len(df) - len(df_masters)
    print(f"  Duplicados detectados               : {cant_duplicados}")
    print(f"  Registros maestros                  : {len(df_masters)}")

    # ── 3. Regla 4: Corrección de registration_date ──────────────────────────
    orders_raw["_cid"]   = pd.to_numeric(orders_raw["customer_id_raw"], errors="coerce")
    orders_raw["_odate"] = pd.to_datetime(orders_raw["order_date_raw"], errors="coerce").dt.date
    # Redirigir órdenes de duplicados al maestro antes de calcular primera compra
    orders_raw["_cid"] = orders_raw["_cid"].apply(
        lambda x: alias_map.get(int(x), int(x)) if pd.notna(x) else x
    )
    primera_compra = (
        orders_raw.dropna(subset=["_odate"])
        .groupby("_cid")["_odate"]
        .min()
        .to_dict()
    )

    df_masters["_flag"]     = None
    df_masters["_reg_date"] = df_masters["registration_date_raw"].apply(_safe_date)

    cant_reg_corregido = 0
    for idx, row in df_masters.iterrows():
        cid      = row["_cid"]
        primera  = primera_compra.get(cid)
        reg_date = row["_reg_date"]
        if primera is None or reg_date is None or reg_date <= primera:
            continue
        df_masters.at[idx, "_reg_date"] = primera
        df_masters.at[idx, "_flag"]     = "FECHAREGISTRO_CORREGIDO"
        cant_reg_corregido += 1

    print(f"  Fechas de registro corregidas       : {cant_reg_corregido}")

    # ── 4. Reglas 1 y 2: Normalización y corrección de género ────────────────
    df_masters["_pnorm"] = (
        df_masters["customer_name_raw"].str.split().str[0].apply(normalizar)
    )
    df_masters = pd.merge(
        df_masters, df_dict,
        left_on="_pnorm", right_on="primer_nombre",
        how="left",
    )

    cant_corregidos   = 0
    cant_no_definidos = 0
    gender_list       = []
    flag_genero_list  = []

    for _, row in df_masters.iterrows():
        genero_norm = GENERO_MAP.get(normalizar(row["gender_raw"]))
        genero_dict = row["genero_asignado"]  # NaN si el nombre no está en el diccionario

        if pd.isna(genero_dict):
            gender_list.append("No Definido")
            flag_genero_list.append("GENERO_NO_DEFINIDO")
            cant_no_definidos += 1
        elif genero_norm != genero_dict:
            gender_list.append(genero_dict)
            flag_genero_list.append("GENERO_CORREGIDO")
            cant_corregidos += 1
        else:
            gender_list.append(genero_dict)
            flag_genero_list.append(None)

    df_masters["_gender"]      = gender_list
    df_masters["_flag_genero"] = flag_genero_list

    print(f"  Géneros corregidos por diccionario  : {cant_corregidos}")
    print(f"  Géneros no definidos (nombre ausente): {cant_no_definidos}")

    # ── 5. Combinar flags y construir DataFrame final ────────────────────────
    def combinar(f1, f2):
        partes = [f for f in [f1, f2] if isinstance(f, str)]
        return "|".join(partes) if partes else None

    rows = []
    for _, r in df_masters.iterrows():
        rows.append({
            "customer_id":       _safe_int(r["_cid"]),
            "customer_code":     str(r["customer_code_raw"]).strip(),
            "customer_name":     str(r["customer_name_raw"]).strip(),
            "gender":            r["_gender"],
            "birth_date":        r["_birth_dt"].date() if pd.notna(r["_birth_dt"]) else None,
            "city":              str(r["city_raw"]).strip(),
            "province":          str(r["province_raw"]).strip(),
            "region":            str(r["region_raw"]).strip(),
            "customer_type":     str(r["customer_type_raw"]).strip(),
            "registration_date": r["_reg_date"],
            "flag_calidad":      combinar(r["_flag"], r["_flag_genero"]),
        })
    df_clean = pd.DataFrame(rows)

    # ── 6. Persistir en staging ──────────────────────────────────────────────
    id_log = log_inicio("stg_customers_limpio")
    try:
        with engine_staging.begin() as conn:
            df_clean.to_sql(
                "stg_customers_limpio", conn,
                schema="dbo", if_exists="append", index=False
            )
            if not df_alias.empty:
                df_alias.to_sql(
                    "alias_clientes", conn,
                    schema="dbo", if_exists="append", index=False
                )
        log_fin(id_log, len(df_clean), cant_duplicados)
        print(f"  stg_customers_limpio : {len(df_clean)} registros cargados.")
        print(f"  alias_clientes       : {len(df_alias)} pares registrados.")
    except Exception as e:
        log_fin(id_log, 0, 0, "ERROR", str(e)[:900])
        raise

    print("=== Calidad clientes completada ===")


if __name__ == "__main__":
    main()
