"""
00_setup.py — Crea las bases de datos CentroMas_DW y CentroMas_Staging
ejecutando los scripts SQL correspondientes.
"""
import os
import sys
import pyodbc

# Asegurar que el root del proyecto esté en sys.path para importar etl.db
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

SERVER = r"lauracornalo\SQLEXPRESS"
DRIVER = "ODBC Driver 18 for SQL Server"
SQL_DIR = os.path.join(os.path.dirname(__file__), "..", "sql")


def get_conn(database="master"):
    return pyodbc.connect(
        f"DRIVER={{{DRIVER}}};"
        f"SERVER={SERVER};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )


def ejecutar_sql(path, database="master"):
    with open(path, encoding="utf-8") as f:
        contenido = f.read()

    # Dividir por GO (ignorando mayúsculas/minúsculas)
    import re
    batches = re.split(r"^\s*GO\s*$", contenido, flags=re.IGNORECASE | re.MULTILINE)

    conn = get_conn(database)
    conn.autocommit = True
    cursor = conn.cursor()
    for batch in batches:
        batch = batch.strip()
        if batch:
            try:
                cursor.execute(batch)
            except pyodbc.Error as e:
                print(f"  [ERROR en batch] {e}\n  Batch: {batch[:120]}")
                raise
    cursor.close()
    conn.close()


def main():
    archivos = [
        ("01_crear_dw.sql",      "master"),
        ("02_crear_staging.sql", "master"),
    ]
    for archivo, db in archivos:
        ruta = os.path.join(SQL_DIR, archivo)
        print(f"Ejecutando {archivo} ...")
        ejecutar_sql(ruta, db)
        print(f"  OK")

    # Verificar conexiones finales
    from etl.db import engine_staging, engine_dw
    from sqlalchemy import text
    for nombre, engine in [("Staging", engine_staging), ("DW", engine_dw)]:
        with engine.connect() as conn:
            db_name = conn.execute(text("SELECT DB_NAME()")).scalar()
            print(f"  Conexión {nombre} OK — base activa: {db_name}")


if __name__ == "__main__":
    main()
